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
//   9. pool-level spend cap: maxCallReserveUSD == the backend's reservation at the bound; the ledger's opt-in per-call
//      bound; a live pool under BATTERY_PAID_TEST_CHILD=hang|crash (no paid_cell runs) charges each killed/crashed cell
//      percell x maxCallReserveUSD, halts at the cap (in-flight reservations included), re-runs killed cells on resume,
//      and refuses a model without a finite bound; a stub pool is not charged and does not halt.
//  10. P0-RETIRE-JSWORLD: the default substrate set has no wasm-actuator key; explicit ones still run, with a stderr
//      note; the manifest's six actuator entries carry the retirement status.
//  11. the prompt actually SENT (stub_prompt families from stub_backend.mjs promptFamily), on every runnable substrate
//      that defines the seam: schelling contentless / minimal / default, sugarscape contentless / informed, zi
//      contentless, dga informed / contentless, cda informed / contentless; a jev model (stub) on one substrate per
//      kind; schelling notool in-process (actuator world). Family "other" fails; the prompt_regime stamp is
//      "contentless" exactly when every prompt was bare-count.
//  13. P4 row diagnostics (cell_diagnostics.mjs): the six aggregate fields follow accuracy_basis in order on stub rows
//      (null where no receipt exists; failure labels from the reply alone); promptShape reads n / [lo,hi] from the
//      hosts' own prompt builders; a live-shape fake (receipts built by the real chatReplyMeta from fake responses, no
//      key, no curl) aggregates exactly the per-call rowDiagnostics; the observer forwards arguments and replies
//      unchanged and skips denied calls.
//  12. money safety: paid_cell reports unsettled + reserve_basis; the pool charges a finished cell's unsettled (B1);
//      bad --cap / --concurrency / --seeds / --ticks / --percell values are refused (B2); a spawn error and a SIGTERM
//      are charged U per cell (A5); a lock refuses a second pool on the same --out and is released on exit (A6);
//      .env-first key read, env only with BATTERY_ALLOW_ENV_KEY=1 (A7, on a temp copy with dummy keys); a no-usage
//      response is booked unsettled; --cell-timeout <= 24 h; the lock precedes the runs.jsonl read; a forced pool
//      throw kills + charges running cells and exits 1; a failed append halts, writes the fallback file, exits 1.
//  14. a native port that fails is the row's `error` (paid_cell.mjs native branch; a fake julia-native port on PATH): a
//      non-zero exit or a signal after an accepted pick, or exit 0 with no END line; exit 0 with one END line is clean,
//      and with two END lines keeps the anomaly flag with no error; the row fields are unchanged; resume re-plans
//      exactly the failed cells.
// Usage: node experiments/battery/test_substrate_dispatch.mjs [--seams schelling,sugarscape,zi] [--no-wasmtime]
// Exit 0 all pass, 1 any failure.
import { spawnSync, execFileSync, spawn } from "node:child_process";
import { existsSync, mkdtempSync, mkdirSync, writeFileSync, chmodSync, readFileSync, rmSync } from "node:fs";
import { tmpdir, hostname } from "node:os";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { SUBSTRATES, SUBSTRATE_ALIASES, resolveSubstrate, primaryMetric, RETIRED_FROM_DEFAULT, isRetiredFromDefault } from "./substrate_keys.mjs";
import { BATTERY_MODELS, maxCallReserveUSD, reserveChat, reserveJev, chatBody, makeLedger, makeChatBackend, chatReplyMeta } from "./openrouter_backend.mjs";
import { stubModeFromEnv, promptFamily } from "./stub_backend.mjs";
import { resolveWasmtime } from "./wasmtime_cmd_runner.mjs";
import { rowDiagnostics } from "./failure_labels.mjs";
import { observeDiagnostics, promptShape } from "./cell_diagnostics.mjs";
import { buildSchellingPrompt } from "./native_augmented_host.mjs";
import { auctionPricePrompt } from "../../wasm/demo/model-hosts.mjs";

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
    const r = spawnSync(process.execPath, [resolve(HERE, "paid_cell.mjs"), ...(args.includes("--model") ? [] : ["--model", "mistral-nemo"]), ...args],
      { cwd: ROOT, env: childEnv(extra), encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
    const line = (r.stdout || "").trim().split("\n").filter(Boolean).pop();
    let row = null; try { row = JSON.parse(line); } catch {}
    return { status: r.status, row, stderr: r.stderr || "" };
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
  const aCell = cell(["--substrate", "c-wasm", "--seam", "schelling", "--seed", "1", "--ticks", "10"]);
  const bCell = cell(["--substrate", "c-wasm-actuator", "--seam", "schelling", "--seed", "1", "--ticks", "10"]);
  const a = aCell.row, b = bCell.row;
  ok(/retired from default runs/.test(aCell.stderr) && /retired from default runs/.test(bCell.stderr), "paid_cell: explicit actuator key runs with the retirement note on stderr");
  ok(a && b && a.substrate_canonical === "c-wasm-actuator" && !("substrate_canonical" in b), "alias stamps");
  const strip = (r) => { const { substrate, substrate_canonical, ...rest } = r; return JSON.stringify(rest); };
  ok(a && b && strip(a) === strip(b) && a.error === null && a.calls > 0, "alias c-wasm == c-wasm-actuator");
  const n = cell(["--substrate", "c-native", "--seam", "schelling", "--seed", "1", "--ticks", "10"]).row;
  ok(n && JSON.stringify(Object.keys(n).slice(0, HIST.length)) === JSON.stringify(HIST), "c-native: historical field order preserved");
  // the P0-NAMES stamps follow the historical fields in order; later appended fields (accuracy_source/accuracy_basis,
  // battery-wave-launch 1(b); others may follow) come after them, so only the prefix is asserted
  ok(n && JSON.stringify(Object.keys(n).slice(HIST.length, HIST.length + 4)) === JSON.stringify(["substrate_kind", "stub_backend", "stub_prompt", "unsettled"])
    && n.substrate_kind === "native" && n.accuracy_source === "port-reported", "c-native: stamps appended");
  console.log(`alias  c-wasm: calls=${a && a.calls} metric=${a && a.metric} | c-wasm-actuator: calls=${b && b.calls} metric=${b && b.metric} | c-native: calls=${n && n.calls} metric=${n && n.metric}`);

  // ---- 13. P4 row diagnostics ------------------------------------------------------------------------------------------
  {
    const DIAG_FIELDS = ["finish_reason_counts", "native_finish_reason_counts", "reasoning_tokens_sum", "reasoning_tokens_reported",
      "reasoning_present_calls", "failure_label_counts"];
    // the model-substrate WASM switch stamps (wasm_switch.mjs wasmStamps) are appended after these, last; not part of P4
    const WASM_STAMPS = ["wasm_sandbox", "wasm_sandbox_source", "wasm_enforced", "wasm_runner", "os_sandbox", "wasm_unenforced_ack", "wasm_relaxation"];
    const tailAfterBasis = (r) => { const k = Object.keys(r); const i = k.indexOf("accuracy_basis"); return k.slice(i + 1).filter((x) => x !== "anomaly" && !WASM_STAMPS.includes(x)); };
    ok(n && JSON.stringify(tailAfterBasis(n)) === JSON.stringify(DIAG_FIELDS), `diag: fields follow accuracy_basis in order (${n && tailAfterBasis(n)})`);
    ok(n && n.finish_reason_counts === null && n.native_finish_reason_counts === null && n.reasoning_tokens_sum === null
      && n.reasoning_tokens_reported === 0 && n.reasoning_present_calls === null && JSON.stringify(n.failure_label_counts) === "{}",
      "diag: stub hash row (no receipts, every reply usable): nulls, 0 reported, no labels");
    for (const [seam, stub, want] of [["schelling", "empty", "empty_other"], ["zi", "empty", "empty_other"], ["zi", "last", null]]) {
      const r = cell(["--substrate", "c-native", "--seam", seam, "--seed", "1", "--ticks", "5"], { BATTERY_STUB_BACKEND: stub }).row;
      const exp = want ? { [want]: r && r.llm_calls } : {};
      ok(r && r.llm_calls > 0 && JSON.stringify(r.failure_label_counts) === JSON.stringify(exp) && r.finish_reason_counts === null
        && !("diag_unknown_prompts" in r), `diag: stub ${stub} ${seam}: failure_label_counts ${JSON.stringify(r && r.failure_label_counts)}`);
    }
    // promptShape against the hosts' own prompt builders
    ok(JSON.stringify(promptShape(buildSchellingPrompt(7, [], "minimal"))) === '{"kind":"index","n":7}', "diag: shape bare-count");
    ok(JSON.stringify(promptShape(buildSchellingPrompt(3, [0.5, 0.25, 1], "rich"))) === '{"kind":"index","n":3}', "diag: shape rich");
    ok(JSON.stringify(promptShape(auctionPricePrompt("buyer", null, 40, 200, 1, 120))) === '{"kind":"value","lo":1,"hi":120}', "diag: shape zi/cda price");
    const described = ["Choose ONE option. Reply with ONLY the integer index of your choice.", "index: description", "0: sugar=1 distance=2", "1: sugar=3 distance=1"].join("\n");
    const notool = "Schelling agent kind=1, threshold=0.55. Current same/other=1/3. Options:\n0: STAY\n1: move to (2,3)\n2: move to (4,4)\nCompute the same-kind fraction each option yields and reply with ONLY the index that maximizes it.";
    ok(promptShape(described).n === 2 && promptShape(notool).n === 3 && promptShape("hello") === null, "diag: shape described / notool / unknown");
    // live-shape fake: receipts as makeChatBackend pushes them (real chatReplyMeta over fake responses); no key, no curl
    const L = makeLedger({ capUSD: 1, perCellCap: 6 });
    L.startCell();
    const resp = (content, fr, nfr, rt, extra = {}) => ({ choices: [{ finish_reason: fr, ...(nfr ? { native_finish_reason: nfr } : {}), message: { content, ...extra } }],
      usage: { prompt_tokens: 10, completion_tokens: 8, ...(rt === undefined ? {} : { completion_tokens_details: { reasoning_tokens: rt } }) } });
    const P_RICH = buildSchellingPrompt(3, [0.5, 0.25, 1], "rich"), P_ZI = auctionPricePrompt("seller", 50, null, 200, 30, 120);
    const script = [   // [prompt, response, shape for the independent per-call rowDiagnostics]
      [P_RICH, resp("2", "stop", "stop", 0), { n: 3 }],
      [P_RICH, resp("", "length", "MAX_TOKENS", 7, { reasoning: "thinking..." }), { n: 3 }],
      [P_RICH, resp("**1**", "stop", null, undefined), { n: 3 }],
      [P_ZI, resp("95", "stop", "stop", undefined), { lo: 30, hi: 120 }],
      [P_ZI, resp("140", "stop", "stop", 0), { lo: 30, hi: 120 }],   // reasoning_tokens 0: no reasoning_leak
      [P_ZI, resp("The price", "length", null, undefined), { lo: 30, hi: 120 }],
      [P_RICH, resp("0", "stop", "stop", 0), { n: 3 }],     // 7th call: per-cell cap 6 -> denied, not diagnosed
    ];
    const queue = [...script];
    const seen = [];
    const fake = { slug: "fake/live-shape", answer(prompt, ident) {
      seen.push(ident);
      if (L.cell.calls >= L.perCellCap) { L.deny("per-cell-cap"); queue.shift(); return ""; }
      const [, j] = queue.shift();
      L.note(0, 10, 8);
      L.receipts.push({ slug: "fake/live-shape", provider: "p", cost: 0, ...chatReplyMeta(j) });
      return j.choices[0].message.content;
    } };
    const D = observeDiagnostics(fake, L, { maxTokens: 8 });
    const outs = script.map(([p], i) => D.backend.answer(p, { toolMode: "tool", i }));
    ok(JSON.stringify(outs) === JSON.stringify(script.map(([, j], i) => (i < 6 ? j.choices[0].message.content : ""))) && seen.every((x, i) => x.i === i),
      "diag: observer forwards arguments and returns replies unchanged");
    const per = script.slice(0, 6).map(([, j, sh]) => {
      const meta = { slug: "fake/live-shape", provider: "p", cost: 0, ...chatReplyMeta(j) }, reply = j.choices[0].message.content;
      if (sh.n) return rowDiagnostics(meta, reply, sh.n, { maxTokens: 8 });
      const d = rowDiagnostics(meta, reply, 0, { maxTokens: 8, grid: { low: sh.lo, high: sh.hi, step: 1 }, maxIndex: sh.hi - sh.lo });
      const v = /^\d+$/.test(reply) ? +reply : null;
      if (v !== null && v >= sh.lo && v <= sh.hi) d.failure_label = null;
      return d;
    });
    const tally = (k) => { const o = {}; for (const d of per) if (typeof d[k] === "string") o[d[k]] = (o[d[k]] || 0) + 1; return o; };
    const rts = per.filter((d) => "reasoning_tokens" in d);
    const expect = { finish_reason_counts: tally("finish_reason"), native_finish_reason_counts: tally("native_finish_reason"),
      reasoning_tokens_sum: rts.length ? rts.reduce((a, d) => a + d.reasoning_tokens, 0) : null, reasoning_tokens_reported: rts.length,
      reasoning_present_calls: per.filter((d) => d.reasoning_present === true).length, failure_label_counts: tally("failure_label") };
    const got = D.aggregate();
    ok(JSON.stringify(got) === JSON.stringify(expect), `diag: live-shape aggregates == per-call rowDiagnostics (${JSON.stringify(got)})`);
    ok(got.reasoning_tokens_reported === 3 && got.reasoning_tokens_sum === 7 && got.reasoning_present_calls === 1
      && JSON.stringify(got.failure_label_counts) === JSON.stringify({ reasoning_leak: 1, marked_up_number: 1, out_of_range_other: 1, visible_reasoning_cut: 1 })
      && got.finish_reason_counts.stop === 4 && got.finish_reason_counts.length === 2 && got.native_finish_reason_counts.MAX_TOKENS === 1
      && D.records.length === 6 && L.denied === 1 && D.unknownPrompts() === 0,
      "diag: live-shape hand-checked values (absent reasoning_tokens not counted; usable 2 and 95 unlabelled; denied call skipped)");
  }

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
    "--ticks", "5", "--concurrency", "1", "--substrates", "c-native", "--models", "no-such-model", "--cap", "0.000001", ...args],
    { cwd: ROOT, env: noStubEnv, encoding: "utf8" });
  let r8 = pool(["--models", "no-such-model", "--cap", "0.000001"], {});            // env has BATTERY_STUB_BACKEND, no --stub
  ok(r8.status === 2 && /REFUSED/.test(r8.stderr), "paid_schelling: live pool with BATTERY_STUB_BACKEND set refused");
  r8 = pool(["--stub", "hash", "--models", "mistral-nemo"], { openrouter_TEST_SENTINEL: "1" });
  ok(r8.status === 2 && /REFUSED/.test(r8.stderr), "paid_schelling: --stub with an openrouter-named var refused");
  r8 = pool(["--stub", "hash", "--models", "mistral-nemo"], {});
  const rows8 = existsSync(join(OUTD, "runs.jsonl")) ? readFileSync(join(OUTD, "runs.jsonl"), "utf8").trim().split("\n").map((l) => JSON.parse(l)) : [];
  ok(r8.status === 0 && rows8.length === 1 && rows8[0].stub_backend === "hash" && rows8[0].substrate_kind === "native" && rows8[0].cost === 0,
    "paid_schelling: --stub pool writes one stub row");
  r8 = live([]);
  ok(r8.status === 2 && /stub row/.test(r8.stderr), "paid_schelling: live pool into a stub --out refused");

  // ---- 9. pool-level spend cap: a live cell that ends without a result is charged its upper bound ----------------------
  // In-process formula checks first. The ledger checks use a cap below the reservation, so even a broken bound check
  // is refused by fits() before callFn (no key read, no curl).
  const BB = 32768, near = (x, y) => Math.abs(x - y) <= 1e-12 * Math.max(1, Math.abs(y));
  for (const m of BATTERY_MODELS) {
    const bound = maxCallReserveUSD(m, BB);
    let exact;
    if (m.jev) { const base = { model: m.slug, state: "" }; const pad = BB - Buffer.byteLength(JSON.stringify(base));
                 exact = reserveJev({ ...base, state: "x".repeat(pad) }, m.ppM); }
    else { const mt = m.maxTokens || 8, base = chatBody(m.slug, "", { maxTokens: mt }); const pad = BB - Buffer.byteLength(JSON.stringify(base));
           const body = chatBody(m.slug, "x".repeat(pad), { maxTokens: mt });
           ok(Buffer.byteLength(JSON.stringify(body)) === BB, `${m.key}: test body is ${BB} bytes`);
           exact = reserveChat(body, m.ppM, m.cpM, mt); }
    ok(Number.isFinite(bound) && near(bound, exact), `maxCallReserveUSD(${m.key}) == the backend reservation at ${BB} B (${bound} vs ${exact})`);
  }
  ok(Number.isNaN(maxCallReserveUSD(undefined, BB)) && Number.isNaN(maxCallReserveUSD(BATTERY_MODELS[0], 0)), "maxCallReserveUSD: unknown model / bad bound -> NaN");
  {
    const m = BATTERY_MODELS.find((x) => x.key === "mistral-nemo");
    const bound = maxCallReserveUSD(m, 1024);
    const big = "x".repeat(4096), bigRes = reserveChat(chatBody(m.slug, big, { maxTokens: 8 }), m.ppM, m.cpM, 8);
    let L = makeLedger({ capUSD: bigRes / 2, perCellCap: 10, maxReserveUSD: bound });
    makeChatBackend(m.slug, m.ppM, m.cpM, L, { maxTokens: 8 }).answer(big);
    ok(L.deniedKind["reserve-over-bound"] === 1 && L.calls === 0, "ledger: a call over the per-call bound is refused (reserve-over-bound)");
    L = makeLedger({ capUSD: bound / 1e6, perCellCap: 10, maxReserveUSD: bound });
    makeChatBackend(m.slug, m.ppM, m.cpM, L, { maxTokens: 8 }).answer("x");
    ok(!L.deniedKind["reserve-over-bound"] && L.deniedKind["global-cap-reserve"] === 1, "ledger: a call under the bound passes it (then refused here by the cap)");
    ok(makeLedger().maxReserveUSD === null, "ledger: no per-call bound by default (historical ledger)");
  }
  // Pool runs: live pools under BATTERY_PAID_TEST_CHILD (no paid_cell child runs: no backend, key or network).
  const U10 = 10 * maxCallReserveUSD(BATTERY_MODELS.find((x) => x.key === "mistral-nemo"), BB);
  const rowsOf = (d) => existsSync(join(d, "runs.jsonl")) ? readFileSync(join(d, "runs.jsonl"), "utf8").trim().split("\n").map((l) => JSON.parse(l)) : [];
  const livePool = (out, hook, args) => spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", out, "--substrates", "c-native",
    "--models", "mistral-nemo", "--ticks", "5", "--percell", "10", ...args],
    { cwd: ROOT, env: { ...noStubEnv, ...(hook ? { BATTERY_PAID_TEST_CHILD: hook } : {}) }, encoding: "utf8" });
  const H = join(TRIP, "pool-hang");
  let r9 = livePool(H, "hang", ["--seeds", "1", "--cap", "1", "--cell-timeout", "1", "--concurrency", "1"]);
  let rows9 = rowsOf(H);
  ok(r9.status === 0 && rows9.length === 1 && /^watchdog: killed/.test(rows9[0].error) && rows9[0].cost === 0 && rows9[0].cost_status === "unknown"
    && rows9[0].charged_upper_bound === +U10.toFixed(8) && rows9[0].charge_basis.percell === 10 && rows9[0].charge_basis.max_body_bytes === BB,
    `pool: a hung live cell is killed and charged percell x maxCallReserveUSD = ${U10} (${JSON.stringify(rows9[0])})`);
  const C = join(TRIP, "pool-crash");
  r9 = livePool(C, "crash", ["--seeds", "4", "--cap", String(2.5 * U10), "--concurrency", "3"]);
  rows9 = rowsOf(C);
  ok(r9.status === 0 && rows9.length === 2 && rows9.every((x) => /^no result \(exit 3/.test(x.error) && x.charged_upper_bound === +U10.toFixed(8)),
    `pool: crashed live cells are charged; at cap 2.5U only 2 launch even with concurrency 3 (${rows9.length} rows)`);
  ok(/GLOBAL CAP/.test(r9.stdout) && /2 cell\(s\) not launched/.test(r9.stdout), "pool: dispatch halts at the cap (actual + charged + next bound)");
  r9 = livePool(C, "crash", ["--seeds", "4", "--cap", String(2.5 * U10), "--plan-only"]);
  let plan9 = null; try { plan9 = JSON.parse(r9.stdout.trim()); } catch {}
  ok(plan9 && plan9.cells.length === 4 && plan9.cells.some((c) => c.seed === 0) && plan9.cells.some((c) => c.seed === 1), "resume: killed cells are re-planned (not done)");
  r9 = livePool(C, "crash", ["--seeds", "4", "--cap", String(10 * U10), "--concurrency", "2"]);
  rows9 = rowsOf(C);
  ok(r9.status === 0 && rows9.length === 6 && rows9.slice(2).map((x) => x.seed).sort().join() === "0,1,2,3"
    && /charged upper bounds \+ unsettled \$/.test(r9.stdout), "resume: the re-run launches every killed cell again and reports prior charges");
  r9 = spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", join(TRIP, "pool-nomodel"), "--models", "no-such-model", "--plan-only"],
    { cwd: ROOT, env: noStubEnv, encoding: "utf8" });
  ok(r9.status === 2 && /no finite spend upper bound/.test(r9.stderr), "pool: a live model without a finite bound is refused before any cell");
  // Stub pools: unaffected (no charge, no cost_status, children keep --cap CAP, no halting on zero spend).
  const SH = join(TRIP, "pool-stub-hang");
  r9 = spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", SH, "--stub", "hash", "--substrates", "c-native", "--models", "mistral-nemo",
    "--seeds", "3", "--cap", "0.000001", "--cell-timeout", "1", "--concurrency", "3"], { cwd: ROOT, env: { ...childEnv(), BATTERY_PAID_TEST_CHILD: "hang" }, encoding: "utf8" });
  rows9 = rowsOf(SH);
  ok(r9.status === 0 && rows9.length === 3 && rows9.every((x) => x.stub_backend === "hash" && x.cost === 0 && !("charged_upper_bound" in x) && !("cost_status" in x))
    && !/GLOBAL CAP/.test(r9.stdout), "stub pool: killed cells are not charged and do not halt dispatch");

  // ---- 10. P0-RETIRE-JSWORLD: the wasm-actuator substrates leave the default set ----------------------------------------
  ok(RETIRED_FROM_DEFAULT.length === 6 && RETIRED_FROM_DEFAULT.every((k) => SUBSTRATES[k].kind === "wasm-actuator"), "RETIRED_FROM_DEFAULT = the six wasm-actuator keys");
  ok(Object.keys(SUBSTRATE_ALIASES).every(isRetiredFromDefault) && !isRetiredFromDefault("c-native") && !isRetiredFromDefault("c-wasm-inguest"), "isRetiredFromDefault: aliases yes, others no");
  const planOf = (args) => { const r = spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", join(TRIP, "pool-plan"), "--stub", "hash",
    "--models", "mistral-nemo", "--plan-only", ...args], { cwd: ROOT, env: childEnv(), encoding: "utf8" });
    let p = null; try { p = JSON.parse(r.stdout.trim()); } catch {} return { r, p }; };
  let pp = planOf([]);
  ok(pp.p && JSON.stringify(pp.p.substrates) === JSON.stringify(["c-native", "cpp-native", "rust-native", "julia-native", "endojs-native"])
    && !/retired/.test(pp.r.stderr), `default substrate set has no retired key (${pp.p && pp.p.substrates})`);
  pp = planOf(["--substrates", "c-wasm,rust-wasm-actuator,c-native"]);
  ok(pp.p && pp.p.substrates.length === 3 && pp.p.cells.length === 3 && (pp.r.stderr.match(/retired from default runs/g) || []).length === 2
    && /report #17/.test(pp.r.stderr), "explicit retired keys still plan, each with a stderr note");
  for (const s of manifest.substrates)
    ok(s.substrate_kind === "wasm-actuator" ? s.status === "retired from default runs 2026-10-02; kept for historical comparison" : !("status" in s), `manifest status ${s.id}`);

  // ---- 11. the prompt actually SENT (stub_prompt families) vs the prompt_regime stamp -----------------------------------
  // Every runnable substrate for schelling --contentless (seed 0, stub last); one substrate per kind/host for the rest.
  ok(promptFamily("Choose one of 3 legal options; reply ONLY an integer index in [0,2].") === "bare-count"
    && promptFamily("Pick the option with the highest same-kind fraction (pre-computed). Reply with ONLY the integer index.\n0: STAY (fraction 1.00)") === "schelling-rich"
    && promptFamily("Choose ONE option. Reply with ONLY the integer index of your choice.\nindex: description") === "described"
    && promptFamily("You are a buyer in a continuous double auction. Public state: best bid=None, best ask=None, ceiling=200.\nReply ...") === "auction-price"
    && promptFamily("hello") === "other", "promptFamily labels");
  const runnable = [];
  for (const [k, spec] of Object.entries(SUBSTRATES)) {
    if (k === "python-native") continue;   // in-process python (run_inloop.py), not a paid_cell substrate
    runnable.push({ k });
    if (spec.kind === "wasm-cmd" && !process.argv.includes("--no-wasmtime") && resolveWasmtime()) runnable.push({ k, runner: "wasmtime" });
  }
  // Seams each substrate defines (paid_cell.mjs): cmd/in-guest from the key table; python-askline has no dga; the native
  // ports run the four node seams; cda runs on the five string-ABI actuators only (not the Julia scalar actuator).
  const seamsOf = (k) => { const sp = SUBSTRATES[k]; if (sp.seams) return sp.seams;
    if (k === "python-askline") return ["schelling", "sugarscape", "zi"];
    const four = ["schelling", "sugarscape", "zi", "dga"];
    return sp.kind === "native" || k === "julia-wasm-actuator" ? four : [...four, "cda"]; };
  const CASES = [
    { what: "schelling --contentless", seam: "schelling", args: ["--contentless", "--ticks", "10"], fam: "bare-count", regime: "contentless" },
    { what: "schelling --prompt-mode minimal", seam: "schelling", args: ["--prompt-mode", "minimal", "--ticks", "5"], fam: "bare-count", regime: "contentless" },
    { what: "schelling (default)", seam: "schelling", args: ["--ticks", "5"], fam: "schelling-rich", regime: "informed" },
    { what: "sugarscape --contentless", seam: "sugarscape", args: ["--contentless", "--ticks", "5"], fam: "bare-count", regime: "contentless" },
    { what: "sugarscape (informed)", seam: "sugarscape", args: ["--ticks", "5"], fam: "described", regime: "informed" },
    { what: "zi --contentless", seam: "zi", args: ["--contentless", "--ticks", "1"], fam: "auction-price", regime: "informed", warn: true },
    { what: "dga (informed)", seam: "dga", args: ["--ticks", "2"], fam: "described", regime: "informed" },
    { what: "dga --contentless", seam: "dga", args: ["--contentless", "--ticks", "2"], fam: "bare-count", regime: "contentless" },
    { what: "cda (informed)", seam: "cda", args: ["--ticks", "2"], fam: "auction-price", regime: "informed" },
    { what: "cda --contentless", seam: "cda", args: ["--contentless", "--ticks", "2"], fam: "auction-price", regime: "informed", warn: true },
    // a jev model (stub): the prompt is built by the host, not the backend, so the family is the same as for a chat model
    { what: "jev schelling --contentless", seam: "schelling", model: "jev-1.13", args: ["--contentless", "--ticks", "5"], fam: "bare-count", regime: "contentless" },
    { what: "jev zi", seam: "zi", model: "jev-1.13", args: ["--ticks", "1"], fam: "auction-price", regime: "informed" },
    { what: "jev sugarscape (informed)", seam: "sugarscape", model: "jev-1.13", args: ["--ticks", "3"], fam: "described", regime: "informed" },
    { what: "jev dga (informed)", seam: "dga", model: "jev-1.13", args: ["--ticks", "2"], fam: "described", regime: "informed" },
    { what: "jev dga --contentless", seam: "dga", model: "jev-1.13", args: ["--contentless", "--ticks", "2"], fam: "bare-count", regime: "contentless" },
  ];
  const checkFamilies = (tag, row, c) => {
    const fams = Object.keys(row.stub_prompt.families);
    ok(!fams.includes("other"), `${tag}: no prompt of family "other" (${JSON.stringify(row.stub_prompt.families)})`);
    ok(fams.length === 1 && fams[0] === c.fam && row.llm_calls > 0, `${tag}: every prompt sent is ${c.fam} (${JSON.stringify(row.stub_prompt.families)})`);
    ok(row.prompt_regime === c.regime && (row.prompt_regime === "contentless") === (fams.length === 1 && fams[0] === "bare-count"),
      `${tag}: stamp ${row.prompt_regime} agrees with the family sent`);
  };
  const famTable = {};
  for (const c of CASES) for (const s of runnable) {
    if (!seamsOf(s.k).includes(c.seam)) continue;
    if (c.model && !["c-native", "python-askline", "c-wasm-actuator", "julia-wasm-actuator", "c-wasm-cmd", "c-wasm-inguest"].includes(s.k)) continue;
    const r = cell(["--substrate", s.k, "--seed", "0", ...UNCAPPED, "--seam", c.seam, ...c.args, ...(s.runner ? ["--runner", s.runner] : []),
      ...(c.model ? ["--model", c.model] : [])], { BATTERY_STUB_BACKEND: "last" });
    const tag = `${c.what} ${s.k}${s.runner ? "/" + s.runner : ""}`;
    if (!ok(r.status === 0 && r.row && r.row.error === null && r.row.stub_prompt, `${tag}: ran (${r.row && r.row.error})`)) continue;
    if (c.model) ok(r.row.model === c.model, `${tag}: model ${c.model}`);
    checkFamilies(tag, r.row, c);
    if (c.warn) ok(/--contentless has no effect/.test(r.stderr), `${tag}: warning printed`);
    (famTable[c.what] ||= {})[`${s.k}${s.runner ? "/" + s.runner : ""}`] = Object.keys(r.row.stub_prompt.families).join("+");
  }
  for (const [what, t] of Object.entries(famTable)) {
    const byFam = {}; for (const [k, f] of Object.entries(t)) (byFam[f] ||= []).push(k);
    console.log(`families  ${what.padEnd(32)} ${Object.entries(byFam).map(([f, ks]) => `${f} x${ks.length}`).join(", ")}`);
  }
  // schelling notool: only the actuator world (wasm/demo/model-hosts.mjs) has a notool prompt, and paid_cell exposes no
  // tool mode, so it is checked in-process through the same runner (runWasmCell) with a counting, zero-spend backend.
  {
    const { runWasmCell } = await import(resolve(HERE, "wasm_cell.mjs"));
    const fams = {};
    await runWasmCell({ dir: "wasm/wasm-artifacts/ccpp-augmented-transpiled", seam: "schelling", seed: 0, ticks: 2,
      backend: { answer(p) { const f = promptFamily(p); fams[f] = (fams[f] || 0) + 1; return ""; } }, worldOpts: { toolMode: "notool" } });
    ok(Object.keys(fams).length === 1 && fams["schelling-notool"] > 0, `schelling notool (actuator world, in-process): ${JSON.stringify(fams)}`);
  }

  // ---- 12. money safety (pre-paid-readiness audit B1, B2, A5, A6) -------------------------------------------------------
  // B1: paid_cell reports `unsettled` (stub: 0) and, with --max-body-bytes, its reserve_basis; the pool charges a
  // finished cell's unsettled before releasing its reservation (at cap U+0.002 a second cell would fit only if it did not).
  {
    const r = cell(["--substrate", "c-native", "--seam", "schelling", "--seed", "1", "--ticks", "3", "--percell", "10", "--max-body-bytes", "32768"]);
    const mb = maxCallReserveUSD(BATTERY_MODELS.find((x) => x.key === "mistral-nemo"), 32768);
    ok(r.row && r.row.unsettled === 0 && r.row.reserve_basis && r.row.reserve_basis.max_body_bytes === 32768
      && near(r.row.reserve_basis.max_call_reserve_usd, mb) && r.row.reserve_basis.per_cell_cap === 10, `paid_cell: unsettled + reserve_basis stamped (${JSON.stringify(r.row && r.row.reserve_basis)})`);
    const ref = cell(["--substrate", "c-wasm-cmd", "--seam", "dga", "--seed", "1"]);
    ok(ref.row && ref.row.unsettled === 0 && ref.status === 2, "paid_cell: a pre-backend refusal row reports unsettled 0");
  }
  const U1 = livePool;   // (alias for readability below)
  const B1D = join(TRIP, "pool-unsettled");
  r9 = U1(B1D, "unsettled", ["--seeds", "3", "--cap", String(U10 + 0.002), "--concurrency", "1"]);
  rows9 = rowsOf(B1D);
  ok(r9.status === 0 && rows9.length === 1 && rows9[0].unsettled === 0.002 && rows9[0].cost === 0.001
    && /\$0\.0010 actual \+ \$0\.0020 charged/.test(r9.stdout) && /2 cell\(s\) not launched/.test(r9.stdout),
    `pool: a finished cell's unsettled is charged (cap U+0.002 admits one cell, not two) (${rows9.length} rows)`);
  // B2: bad numeric flags are refused before anything runs
  for (const [args, what] of [[["--cap", "abc"], "cap abc"], [["--cap", "0"], "cap 0"], [["--cap", "-1"], "cap -1"], [["--cap", "NaN"], "cap NaN"],
    [["--cap", "Infinity"], "cap Infinity"], [["--cap"], "cap with no value"], [["--cap", ""], "cap empty"], [["--concurrency", "0"], "concurrency 0"],
    [["--concurrency", "1.5"], "concurrency 1.5"], [["--seeds", "0"], "seeds 0"], [["--ticks", "x"], "ticks x"], [["--percell", "0"], "percell 0"],
    [["--max-body-bytes", "-5"], "max-body-bytes -5"], [["--cell-timeout", "abc"], "cell-timeout abc"]]) {
    const r = spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", join(TRIP, "pool-b2"), "--substrates", "c-native",
      "--models", "mistral-nemo", "--plan-only", ...args], { cwd: ROOT, env: noStubEnv, encoding: "utf8" });
    ok(r.status === 2 && /REFUSED/.test(r.stderr) && !/"cells"/.test(r.stdout), `B2: ${what} refused`);
  }
  // A5: a spawn error is charged like a kill
  const SE = join(TRIP, "pool-spawnerr");
  r9 = livePool(SE, "spawn-error", ["--seeds", "1", "--cap", "1", "--concurrency", "1"]);
  rows9 = rowsOf(SE);
  ok(r9.status === 0 && rows9.length === 1 && /^spawn error: ENOENT/.test(rows9[0].error) && rows9[0].charged_upper_bound === +U10.toFixed(8)
    && rows9[0].cost_status === "unknown", `pool: a spawn error is charged U (${JSON.stringify(rows9[0])})`);
  // A6: a held lock refuses a second pool; no lock is left behind by a finished pool
  ok(!existsSync(join(C, ".paid_schelling.lock")) && !existsSync(join(SE, ".paid_schelling.lock")), "lock: removed when a pool finishes");
  const LD = join(TRIP, "pool-locked");
  mkdirSync(LD, { recursive: true });
  writeFileSync(join(LD, ".paid_schelling.lock"), JSON.stringify({ pid: 2147483646, host: hostname(), started: "2026-10-02T00:00:00Z" }) + "\n");
  r9 = livePool(LD, "crash", ["--seeds", "1", "--cap", "1"]);
  ok(r9.status === 2 && /REFUSED/.test(r9.stderr) && /not running/.test(r9.stderr) && rowsOf(LD).length === 0 && existsSync(join(LD, ".paid_schelling.lock")),
    "lock: a second pool on a locked --out is refused; a stale lock is reported (pid not running) and kept");
  // A5 + A6 live: a running pool holds the lock (a second pool is refused); SIGTERM kills its children, charges each, exits 143
  {
    const SD = join(TRIP, "pool-sigterm");
    const first = spawn(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", SD, "--substrates", "c-native", "--models", "mistral-nemo",
      "--ticks", "5", "--percell", "10", "--seeds", "2", "--concurrency", "2", "--cap", "1", "--cell-timeout", "120"],
      { cwd: ROOT, env: { ...noStubEnv, BATTERY_PAID_TEST_CHILD: "hang" }, stdio: ["ignore", "pipe", "pipe"] });
    let so = ""; first.stdout.on("data", (d) => { so += d; });
    const closed = new Promise((res) => first.on("close", (code, signal) => res({ code, signal })));
    const t0 = Date.now();
    while (!/cells to run/.test(so) && Date.now() - t0 < 30000) await new Promise((r) => setTimeout(r, 100));
    await new Promise((r) => setTimeout(r, 1000));   // both hang children spawned
    const second = livePool(SD, "crash", ["--seeds", "1", "--cap", "1"]);
    ok(second.status === 2 && /\.paid_schelling\.lock exists/.test(second.stderr) && /alive/.test(second.stderr), "lock: a second pool on a running pool's --out is refused");
    first.kill("SIGTERM");
    const res = await closed;
    const rows = rowsOf(SD);
    ok(res.code === 143 && rows.length === 2 && rows.every((x) => /^pool interrupted \(SIGTERM\)/.test(x.error) && x.charged_upper_bound === +U10.toFixed(8))
      && !existsSync(join(SD, ".paid_schelling.lock")), `SIGTERM: children killed, each charged U, exit 143, lock released (code ${res.code}, ${rows.length} rows)`);
  }

  // A7: readKey reads .env first; the environment is used only with BATTERY_ALLOW_ENV_KEY=1. Run on a COPY of the module
  // in a temp tree (its ROOT is that tree, so the repo .env is never on the path), a DUMMY key, and a fake curl that
  // records its stdin (the curl config carrying the key) and fails.
  {
    const A7 = join(TRIP, "a7"), BIN = join(TRIP, "a7bin"), STDIN = join(TRIP, "a7-curl-stdin");
    mkdirSync(join(A7, "experiments", "battery"), { recursive: true }); mkdirSync(BIN, { recursive: true });
    writeFileSync(join(A7, "experiments", "battery", "openrouter_backend.mjs"), readFileSync(resolve(HERE, "openrouter_backend.mjs")));
    writeFileSync(join(BIN, "curl"), `#!/bin/sh\ncat >> "${STDIN}"\nexit 7\n`); chmodSync(join(BIN, "curl"), 0o755);
    writeFileSync(join(A7, "driver.mjs"), `import * as B from "./experiments/battery/openrouter_backend.mjs";
      const L = B.makeLedger(); B.makeBackend(B.BATTERY_MODELS.find((m) => m.key === "llama-3.1-8b"), L).answer("x");
      console.log(JSON.stringify(L.deniedKind));`);
    const run = (extra) => { rmSync(STDIN, { force: true });
      const r = spawnSync(process.execPath, ["driver.mjs"], { cwd: A7, encoding: "utf8",
        env: { ...baseEnv, PATH: `${BIN}:${process.env.PATH}`, OPENROUTER_API_KEY: "DUMMY-ENV-KEY", ...extra } });
      return { dk: (() => { try { return JSON.parse(r.stdout.trim()); } catch { return null; } })(), stdin: existsSync(STDIN) ? readFileSync(STDIN, "utf8") : null }; };
    let a7 = run({});
    ok(a7.dk && a7.dk["no-key"] === 1 && a7.stdin === null, `A7: no .env and no opt-in -> no-key, curl never runs (${JSON.stringify(a7.dk)})`);
    a7 = run({ BATTERY_ALLOW_ENV_KEY: "1" });
    ok(a7.stdin !== null && a7.stdin.includes("DUMMY-ENV-KEY") && a7.dk && a7.dk["backend-unavailable"] === 1, "A7: BATTERY_ALLOW_ENV_KEY=1 -> the env key is used");
    writeFileSync(join(A7, ".env"), "openrouter_API_KEY=DUMMY-DOTENV-KEY\n");
    a7 = run({ BATTERY_ALLOW_ENV_KEY: "1" });
    ok(a7.stdin !== null && a7.stdin.includes("DUMMY-DOTENV-KEY") && !a7.stdin.includes("DUMMY-ENV-KEY"), "A7: .env is read first, even with the opt-in");
    // Re-audit 3: a successful response with no usable `usage` is booked as unsettled at its reservation (not $0).
    // Same temp tree (DUMMY .env); a fake curl that answers 200 with FAKE_BODY (no key needed beyond the dummy).
    const BIN3 = join(TRIP, "a7bin-ok");
    mkdirSync(BIN3, { recursive: true });
    writeFileSync(join(BIN3, "curl"), `#!/bin/sh\ncat > /dev/null\nprintf '%s' "$FAKE_BODY"\nexit 0\n`); chmodSync(join(BIN3, "curl"), 0o755);
    writeFileSync(join(A7, "driver3.mjs"), `import * as B from "./experiments/battery/openrouter_backend.mjs";
      const llama = B.BATTERY_MODELS.find((m) => m.key === "llama-3.1-8b"), jev = B.BATTERY_MODELS.find((m) => m.jev);
      const P = "Pick.\\n0: a\\n1: b";
      const L = B.makeLedger(); const t = B.makeBackend(llama, L).answer(P);
      const rc = B.reserveChat(B.chatBody(llama.slug, P, { maxTokens: llama.maxTokens, temperature: 0 }), llama.ppM, llama.cpM, llama.maxTokens);
      const J = B.makeLedger(); const tj = B.makeBackend(jev, J).answer(P);
      const rj = B.reserveJev({ model: jev.slug, state: P, questions: { choice: { type: "choice", instructions: "Pick the best option index.", criteria: { 0: "a", 1: "b" } } } }, jev.ppM);
      console.log(JSON.stringify({ chat: { t, spent: L.spent, unsettled: L.unsettled, unpriced: L.unpriced, calls: L.calls, rc },
                                   jev: { tj, spent: J.spent, unsettled: J.unsettled, unpriced: J.unpriced, calls: J.calls, rj } }));`);
    const run3 = (body) => { const r = spawnSync(process.execPath, ["driver3.mjs"], { cwd: A7, encoding: "utf8",
      env: { ...baseEnv, PATH: `${BIN3}:${process.env.PATH}`, FAKE_BODY: body } }); try { return JSON.parse(r.stdout.trim()); } catch { return null; } };
    let o3 = run3(JSON.stringify({ choices: [{ message: { content: "1" } }], answers: { choice: { choice: "1" } } }));
    ok(o3 && o3.chat.t === "1" && o3.chat.spent === 0 && o3.chat.unpriced === 1 && o3.chat.calls === 1 && o3.chat.rc > 0 && near(o3.chat.unsettled, o3.chat.rc),
      `no-usage chat response: booked unsettled at its reservation (${JSON.stringify(o3 && o3.chat)})`);
    ok(o3 && o3.jev.tj === "1" && o3.jev.spent === 0 && o3.jev.unpriced === 1 && o3.jev.rj > 0 && near(o3.jev.unsettled, o3.jev.rj),
      `no-usage jev response: booked unsettled at its reservation (${JSON.stringify(o3 && o3.jev)})`);
    o3 = run3(JSON.stringify({ choices: [{ message: { content: "1" } }], usage: { prompt_tokens: 10, completion_tokens: 1, input_tokens: 10 },
      answers: { choice: { choice: "1" } } }));
    ok(o3 && o3.chat.unsettled === 0 && o3.chat.unpriced === 0 && o3.chat.spent > 0 && o3.jev.unsettled === 0 && o3.jev.spent > 0,
      "control: a response WITH usage is priced (no unsettled)");
  }
  // Re-audit 4: --cell-timeout is capped at 24 h
  for (const [v, good] of [["86400", true], ["86401", false], ["3000000", false]]) {
    const r = spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", join(TRIP, "pool-ct"), "--substrates", "c-native",
      "--models", "mistral-nemo", "--plan-only", "--cell-timeout", v], { cwd: ROOT, env: noStubEnv, encoding: "utf8" });
    ok(good ? r.status === 0 : (r.status === 2 && /cell-timeout must be <= 86400/.test(r.stderr)), `--cell-timeout ${v} ${good ? "accepted" : "refused"}`);
  }
  // Re-audit 5: the lock is taken BEFORE runs.jsonl is read (a locked --out holding stub rows is refused for the lock)
  {
    const L5 = join(TRIP, "pool-lock-first");
    mkdirSync(L5, { recursive: true });
    writeFileSync(join(L5, "runs.jsonl"), JSON.stringify({ substrate: "c-native", model: "mistral-nemo", seed: 0, stub_backend: "hash", cost: 0 }) + "\n");
    writeFileSync(join(L5, ".paid_schelling.lock"), JSON.stringify({ pid: 2147483646, host: hostname(), started: "x" }) + "\n");
    const r = livePool(L5, "crash", ["--seeds", "1", "--cap", "1"]);
    ok(r.status === 2 && /\.paid_schelling\.lock exists/.test(r.stderr) && !/stub row/.test(r.stderr), "lock is checked before runs.jsonl is read");
  }
  // Re-audit 1: an uncaught exception in the pool kills the running children and charges each before the lock goes
  {
    const TD = join(TRIP, "pool-throw");
    const r = spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", TD, "--substrates", "c-native", "--models", "mistral-nemo",
      "--ticks", "5", "--percell", "10", "--seeds", "2", "--concurrency", "2", "--cap", "1", "--cell-timeout", "120"],
      { cwd: ROOT, env: { ...noStubEnv, BATTERY_PAID_TEST_CHILD: "hang", BATTERY_PAID_TEST_POOL_THROW: "1500" }, encoding: "utf8", timeout: 60000 });
    const rows = rowsOf(TD);
    ok(r.status === 1 && rows.length === 2 && rows.every((x) => /^pool interrupted \(uncaughtException: test hook: forced pool throw\)/.test(x.error)
      && x.charged_upper_bound === +U10.toFixed(8)) && !existsSync(join(TD, ".paid_schelling.lock")),
      `forced throw: children killed and charged U, exit 1, lock released (status ${r.status}, ${rows.length} rows)`);
  }
  // Re-audit 6/8: a failed append halts (labelled as a write failure), keeps the charge (stderr + fallback file), exits 1
  {
    const WD = join(TRIP, "pool-ro");
    mkdirSync(WD, { recursive: true });
    writeFileSync(join(WD, "runs.jsonl"), ""); chmodSync(join(WD, "runs.jsonl"), 0o444);
    const r = livePool(WD, "crash", ["--seeds", "3", "--cap", "1", "--concurrency", "1"]);
    const fb = `${WD}.charges-fallback.jsonl`;
    const fbRows = existsSync(fb) ? readFileSync(fb, "utf8").trim().split("\n").map((l) => JSON.parse(l)) : [];
    ok(r.status === 1 && /RUNS\.JSONL WRITE FAILED/.test(r.stdout) && !/GLOBAL CAP/.test(r.stdout) && /append FAILED/.test(r.stderr)
      && fbRows.length === 1 && fbRows[0].charged_upper_bound === +U10.toFixed(8) && fbRows[0].runs_jsonl_write_error,
      `failed append: halted as a write failure, charge in the fallback file, exit 1 (status ${r.status}, ${fbRows.length} fallback rows)`);
    chmodSync(join(WD, "runs.jsonl"), 0o644);
  }

  // ---- 14. native port failure is the row's error (paid_cell.mjs native branch) ---------------------------------------
  // A fake `julia` first on PATH stands in for the julia-native port (registry cmd "julia"): it sends one ASK, reads the
  // reply (the stub's pick is accepted), then ends per FAKE_PORT_MODE. Zero spend: stub backend, tripwire curl.
  {
    const FB = join(TRIP, "fakeport-bin");
    mkdirSync(FB, { recursive: true });
    writeFileSync(join(FB, "julia"), `#!/bin/sh
echo "ASK 3"
read reply
case "$FAKE_PORT_MODE" in
  crash)  echo "END segregation=0.5"; exit 3 ;;
  noend)  exit 0 ;;
  clean)  echo "END segregation=0.5"; exit 0 ;;
  twoend) echo "END segregation=0.1"; echo "END segregation=0.5"; exit 0 ;;
  signal) kill -9 $$ ;;
esac
`);
    chmodSync(join(FB, "julia"), 0o755);
    const fake = (mode, seed) => cell(["--substrate", "julia-native", "--seam", "schelling", "--seed", String(seed), "--ticks", "5"],
      { PATH: `${FB}:${TRIP}:${process.env.PATH}`, FAKE_PORT_MODE: mode });
    const rows14 = {};
    for (const [mode, seed] of [["crash", 0], ["noend", 1], ["clean", 2], ["twoend", 3], ["signal", 4]]) rows14[mode] = fake(mode, seed);
    const { crash, noend, clean, twoend, signal } = rows14;
    ok(Object.values(rows14).every((x) => x.status === 0 && x.row), "native: every fake-port cell exits 0 with a row (a failed port is a row error, not a paid_cell crash)");
    ok(crash.row && crash.row.accepted === 1 && crash.row.error === "native port exit 3" && crash.row.metric === 0.5,
      `native: exit 3 after an accepted pick -> error (accepted=${crash.row && crash.row.accepted} error=${crash.row && crash.row.error})`);
    ok(signal.row && signal.row.accepted === 1 && signal.row.error === "native port exit null", `native: killed by a signal -> error (${signal.row && signal.row.error})`);
    ok(noend.row && noend.row.accepted === 1 && noend.row.error === "native port printed no END line" && noend.row.metric === null,
      `native: exit 0 with no END line -> error (${noend.row && noend.row.error})`);
    ok(clean.row && clean.row.accepted === 1 && clean.row.error === null && clean.row.metric === 0.5 && !("anomaly" in clean.row)
      && !("exit_code" in clean.row), "native: exit 0 with one END line -> no error, no anomaly, row schema unchanged");
    ok(twoend.row && twoend.row.error === null && twoend.row.metric === 0.5 && twoend.row.anomaly && twoend.row.anomaly.end_lines === 2,
      `native: exit 0 with two END lines -> no error, anomaly kept, metric from the last (${JSON.stringify(twoend.row && twoend.row.anomaly)})`);
    ok(JSON.stringify(Object.keys(crash.row || {})) === JSON.stringify(Object.keys(clean.row || {})), "native: an error row has the same fields as a clean row");
    // Resume (paid_schelling.mjs): the same rows as live rows (stub stamps removed) -> only the failed cells are re-planned.
    const RD = join(TRIP, "pool-native-exit");
    mkdirSync(RD, { recursive: true });
    writeFileSync(join(RD, "runs.jsonl"), Object.values(rows14).map(({ row }) => {
      const x = { ...row }; delete x.stub_backend; delete x.stub_prompt; return JSON.stringify(x); }).join("\n") + "\n");
    const rp = spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", RD, "--substrates", "julia-native", "--models", "mistral-nemo",
      "--seeds", "5", "--plan-only"], { cwd: ROOT, env: noStubEnv, encoding: "utf8" });
    let plan14 = null; try { plan14 = JSON.parse(rp.stdout.trim()); } catch {}
    const replanned = plan14 ? plan14.cells.map((c) => c.seed).sort((a, b) => a - b).join(",") : null;
    ok(replanned === "0,1,4", `resume re-plans exactly the failed native cells (seeds ${replanned}; expected 0,1,4)`);
  }

  // ---- 15. fail-closed argv (incident 2026-10-06: an ignored --stub flag went live) -----------------------------------
  // Every refusal is exit 2 with a zero-spend row, before any backend exists; the tripwire below checks no curl ran.
  {
    const live = { BATTERY_STUB_BACKEND: "" };   // stubModeFromEnv: "" = no stub
    const base = ["--substrate", "c-native", "--seam", "zi", "--seed", "1", "--ticks", "5"];
    const refused = (r, re) => r.status === 2 && r.row && re.test(r.row.error) && r.row.cost === 0 && r.row.calls === 0;
    let r15 = cell([...base, "--stub", "hash"], live);
    ok(refused(r15, /--stub is not a paid_cell\.mjs flag.*BATTERY_STUB_BACKEND/), `--stub (no stub env) refused, never live (${r15.row && r15.row.error})`);
    r15 = cell([...base, "--stub", "hash"]);
    ok(refused(r15, /--stub is not a paid_cell\.mjs flag/), "--stub refused under a stub env too");
    r15 = cell([...base, "--bogus"]);
    ok(refused(r15, /unknown or incomplete argument "--bogus"/), "an unknown flag is refused");
    r15 = cell([...base, "stray"]);
    ok(refused(r15, /unknown or incomplete argument "stray"/), "a stray positional argument is refused");
    r15 = cell([...base, "--cap"]);
    ok(refused(r15, /unknown or incomplete argument "--cap"/), "a value flag with no value is refused");
    r15 = cell([...base, "--model", "--live"], live);
    ok(refused(r15, /unknown or incomplete argument "--model"/), "a flag as another flag's value is refused (--model --live never opts in)");
    r15 = cell(base, live);
    ok(refused(r15, /a live cell needs --live/), "no stub and no --live: refused");
    r15 = cell([...base, "--live"]);
    ok(refused(r15, /--live with BATTERY_STUB_BACKEND=hash: choose one/), "--live with a stub env: refused");
    r15 = cell([...base, "--metadata", "--capture", "--prompt-mode", "rich"]);
    ok(r15.status === 0 && r15.row && r15.row.error === null && r15.row.stub_backend === "hash", "known flags under a stub env still run");
  }

  // ---- 6. tripwire ----------------------------------------------------------------------------------------------------
  ok(!existsSync(MARK), "tripwire: curl never invoked");
} finally {
  rmSync(TRIP, { recursive: true, force: true });
}
console.log(`\n${passes} passed, ${fails} failed`);
process.exit(fails ? 1 : 0);
