// experiments/battery/test_launch_wave.mjs — battery-wave-launch step 1: the wave launcher's gates and dry run (c),
// paid_schelling's resume prior-charge cap (a), the accuracy labels on result rows (b), and the END-line anomaly flag.
//
// Reader: @code-hygiene / @security re-checking the launcher. ZERO SPEND: no key is read or set; every child runs with
// a tripwire `curl` first on PATH (the test fails if it ran); live paid_schelling pools run only under
// BATTERY_PAID_TEST_CHILD=crash (no paid_cell child, so no backend); --live is only ever invoked WITHOUT
// --credit-limit-confirmed (G6 fails, so it is refused) AND with BATTERY_WAVE_TEST_NO_SPAWN=1 (no pool even if it passed).
// Usage: node experiments/battery/test_launch_wave.mjs [--no-dry]   (--no-dry skips the small stub dry run)
// Exit 0 all pass, 1 any failure.
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, mkdirSync, writeFileSync, readFileSync, chmodSync, rmSync, readdirSync } from "node:fs";
import { tmpdir, hostname } from "node:os";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { BATTERY_MODELS, maxCallReserveUSD } from "./openrouter_backend.mjs";
import { runNativeAugmented } from "./native_augmented_host.mjs";
import { SCHELLING_ACCURACY_BASIS } from "./substrate_keys.mjs";
import { priorSpend } from "./prior_spend.mjs";
import { resolveWasmtime } from "./wasmtime_cmd_runner.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const LW = resolve(HERE, "launch_wave.mjs"), PS = resolve(HERE, "paid_schelling.mjs"), PC = resolve(HERE, "paid_cell.mjs");
const MANIFEST = JSON.parse(readFileSync(resolve(HERE, "waves/lean-2026-10.json"), "utf8"));
let fails = 0, passes = 0;
const ok = (c, msg) => { if (c) passes++; else { fails++; console.log("FAIL " + msg); } return !!c; };

const T = mkdtempSync(join(tmpdir(), "ba-wave-test-"));
const MARK = join(T, "CURL_CALLED");
writeFileSync(join(T, "curl"), `#!/bin/sh\necho "$@" >> "${MARK}"\nexit 7\n`); chmodSync(join(T, "curl"), 0o755);
const baseEnv = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/openrouter|api[_-]?key/i.test(k)
  && k !== "BATTERY_STUB_BACKEND" && k !== "BATTERY_ALLOW_ENV_KEY"));
const env = (extra = {}) => ({ ...baseEnv, PATH: `${T}:${process.env.PATH}`, BATTERY_WAVE_TEST_NO_SPAWN: "1", ...extra });
const run = (script, args, extra = {}, opts = {}) => spawnSync(process.execPath, [script, ...args],
  { cwd: ROOT, env: env(extra), encoding: "utf8", maxBuffer: 64 * 1024 * 1024, ...opts });
const gateLine = (out, g) => (out.match(new RegExp(`^  ${g} (PASS|FAIL|STUB) — .*$`, "m")) || [""])[0];
const writeManifest = (name, patch) => { const p = join(T, name); writeFileSync(p, JSON.stringify(patch({ ...structuredClone(MANIFEST) }), null, 1)); return p; };

try {
  // ---- 1. the cell list -------------------------------------------------------------------------------------------------
  let r = run(LW, ["--plan"]);
  let plan = null; try { plan = JSON.parse(r.stdout.trim().split("\n").pop()); } catch {}
  // Expected sizes DERIVED from the manifest (H8), plus deliberate PINS of the operator's decision (2026-10-02): 8,240
  // cells, 7 pools, 16 substrates. A manifest edit that changes the wave must change these pins too.
  const PIN = { cells: 8240, pools: 7, substrates: 16 };
  const subsOf = (part) => MANIFEST.substrate_sets[part.substrates];
  const derived = { cells: MANIFEST.parts.reduce((a, p) => a + subsOf(p).length * p.blocks.length * p.models.length * p.seeds, 0),
    pools: MANIFEST.parts.reduce((a, p) => a + p.blocks.length, 0), substrates: new Set(MANIFEST.parts.flatMap(subsOf)).size };
  ok(derived.cells === PIN.cells && derived.cells === MANIFEST.expected_cells && derived.pools === PIN.pools && derived.substrates === PIN.substrates,
    `manifest: derived ${JSON.stringify(derived)} == pins ${JSON.stringify(PIN)} and expected_cells`);
  ok(MANIFEST.substrate_sets.r1min12.every((s) => MANIFEST.substrate_sets.main16.includes(s)), "manifest: r1min12 is a subset of main16");
  ok(r.status === 0 && plan && plan.cells === derived.cells && plan.pools.length === derived.pools && plan.substrates.length === derived.substrates,
    `plan: ${derived.cells} cells, ${derived.pools} pools, ${derived.substrates} substrates (${plan && plan.cells})`);
  const poolCells = (part) => subsOf(part).length * part.models.length * part.seeds;
  ok(plan && MANIFEST.parts.every((part) => plan.pools.filter((p) => p.out.startsWith(part.name + "/")).every((p) => p.cells === poolCells(part))),
    `plan: per-pool cells = substrates x models x seeds of its part (${MANIFEST.parts.map((p) => `${p.name} ${poolCells(p)}`).join(", ")})`);
  ok(/run order \(parts\[\] then blocks\[\]\).*starved first/.test(r.stdout) && /^\s+7\. r1min\/zi-informed/m.test(r.stdout), "plan: prints the pool order and the starvation note");
  const kinds = { native: 0, cmd: 0, inguest: 0 };
  for (const s of plan ? plan.substrates : []) kinds[/-wasm-cmd$/.test(s) ? "cmd" : /inguest$|-guest$/.test(s) ? "inguest" : "native"]++;
  ok(kinds.native === 6 && kinds.cmd === 3 && kinds.inguest === 7, `plan: 5 native + python-askline, 3 wasm-cmd, 7 in-guest (${JSON.stringify(kinds)})`);
  r = run(LW, ["--plan", "--manifest", writeManifest("m-count.json", (m) => ({ ...m, expected_cells: 8000 }))]);
  ok(r.status === 2 && new RegExp(`builds ${derived.cells} cells, expected_cells is 8000`).test(r.stderr), "a manifest whose cell count != expected_cells is refused");
  r = run(LW, ["--plan", "--manifest", writeManifest("m-actuator.json", (m) => { m.substrate_sets.main16 = [...m.substrate_sets.main16.slice(1), "c-wasm-actuator"]; return m; })]);
  ok(r.status === 2 && /retired wasm-actuator/.test(r.stderr), "a retired wasm-actuator substrate in the manifest is refused");
  r = run(LW, []);
  ok(r.status === 2 && /exactly one of/.test(r.stderr), "no mode: refused");
  r = run(LW, ["--live", "--sample", "1"]);
  ok(r.status === 2 && /dry-run options/.test(r.stderr), "--live with --sample: refused");

  // ---- 2. gates (--gates-only; nothing runs) ------------------------------------------------------------------------------
  const head = spawnSync("git", ["rev-parse", "HEAD"], { cwd: ROOT, encoding: "utf8" }).stdout.trim();
  // A test manifest whose G3/G5 inputs are temp files; the real G1/G2 state of this checkout is whatever it is.
  const ledger = (rows) => { const p = join(T, `ledger-${Math.random().toString(36).slice(2)}.md`);
    writeFileSync(p, "# ledger\n\n| when | session | run | models | calls | concurrency | worst case $ | operator budget line | status | actual $ |\n"
      + "|---|---|---|---|---|---|---|---|---|---|\n" + rows.map((x) => `| x | ${x.s} | ${x.run} | m | 1 | ${x.c} | 1 | 1 | ${x.st} | |`).join("\n") + "\n"); return p; };
  const gates = (args, extra) => { const x = run(LW, ["--gates-only", ...args], extra); return { ...x, all: x.stdout + x.stderr }; };
  let g = gates(["--ledger", ledger([{ s: "26", run: "Lean wave", c: 16, st: "announced" }])]);
  ok(/G4 PASS/.test(gateLine(g.stdout, "G4")), "G4: clean environment passes");
  ok(/G5 PASS/.test(gateLine(g.stdout, "G5")), "G5: our row announced, nothing else running");
  ok(/G6 FAIL/.test(gateLine(g.stdout, "G6")), "G6: no --credit-limit-confirmed fails outside --dry-run");
  // labels are keyed block|substrate: main's 5 blocks x 16 + r1min's 2 blocks x 12 overlap main (same keys) -> 80
  const labelKeys = new Set(MANIFEST.parts.flatMap((p) => p.blocks.flatMap((b) => subsOf(p).map((s) => `${b}|${s}`)))).size;
  ok(/G7 PASS/.test(gateLine(g.stdout, "G7")) && new RegExp(`${labelKeys} substrate x block labels`).test(g.stdout), `G7: ${labelKeys} substrate x block labels recorded and match`);
  ok(/NOTE \(T0\).*LAST END line.*anomaly\.end_lines/.test(g.stdout), "gate output states the END-line rule");
  ok(g.status === 1 && /GATES: FAIL/.test(g.stdout), "gates-only exits 1 when a gate fails");
  g = gates([], { openrouter_TEST_SENTINEL: "1" });
  ok(/G4 FAIL/.test(gateLine(g.stdout, "G4")) && /openrouter_TEST_SENTINEL/.test(g.stdout), "G4: an openrouter-named variable fails (name only)");
  g = gates([], { BATTERY_ALLOW_ENV_KEY: "1" });
  ok(/G4 FAIL/.test(gateLine(g.stdout, "G4")), "G4: BATTERY_ALLOW_ENV_KEY fails");
  g = gates([], { SOME_API_KEY: "x" });
  ok(/G4 FAIL/.test(gateLine(g.stdout, "G4")), "G4: an *API_KEY variable fails");
  g = gates(["--ledger", ledger([{ s: "93", run: "other run", c: 4, st: "running" }])]);
  ok(/G5 FAIL/.test(gateLine(g.stdout, "G5")) && /no row matching/.test(g.stdout), "G5: no row for this wave fails");
  g = gates(["--ledger", ledger([{ s: "26", run: "Lean wave", c: 16, st: "announced" }, { s: "93", run: "other", c: 8, st: "running" }])]);
  ok(/G5 FAIL/.test(gateLine(g.stdout, "G5")) && /other running 8 \+ ours 16 > 20/.test(g.stdout), "G5: 8 running elsewhere + 16 > 20 fails");
  g = gates(["--ledger", ledger([{ s: "26", run: "Lean wave", c: 16, st: "running" }, { s: "93", run: "other", c: 4, st: "running" }, { s: "6d", run: "x", c: 9, st: "done" }])]);
  ok(/G5 PASS/.test(gateLine(g.stdout, "G5")), "G5: our row running, 4 running elsewhere (done rows ignored) passes");
  g = gates(["--ledger", ledger([{ s: "26", run: "Lean wave", c: 16, st: "announced" }, { s: "93", run: "other", c: "—", st: "running" }])]);
  ok(/G5 FAIL/.test(gateLine(g.stdout, "G5")) && /no numeric concurrency/.test(g.stdout), "G5: a running row without a numeric concurrency fails");
  g = gates(["--ledger", ledger([{ s: "26", run: "Lean wave", c: 16, st: "done" }])]);
  ok(/G5 FAIL/.test(gateLine(g.stdout, "G5")), "G5: our row done fails");
  g = gates(["--credit-limit-confirmed", "50"]);
  ok(/G6 FAIL/.test(gateLine(g.stdout, "G6")) && /< cap \$78/.test(g.stdout), "G6: a credit limit below the cap fails");
  g = gates(["--credit-limit-confirmed", "100"]);
  ok(/G6 PASS/.test(gateLine(g.stdout, "G6")), "G6: a credit limit >= the cap passes (attestation)");
  g = gates(["--manifest", writeManifest("m-acc.json", (m) => { m.accuracy_labels.accuracy_basis_by_seam.schelling = "rule"; return m; })]);
  ok(/G7 FAIL/.test(gateLine(g.stdout, "G7")), "G7: a manifest whose schelling basis is not the provisional label fails");
  // G3 on temp evidence (the manifest's G3 path list replaced by a stable path, wit-model)
  const ev = (name, text) => { const p = join(T, name); writeFileSync(p, text); return p; };
  const g3m = writeManifest("m-g3.json", (m) => { m.gates.g3_deny_probes = [
    { path: "x", required: true, pass_patterns: ["^ALL PASS", "^# exit code: 0\\s*$"], paths: ["wit-model"] }]; return m; });
  const g3 = (file) => { const x = gates(["--manifest", g3m, "--deny-probe", file]); return gateLine(x.stdout, "G3"); };
  ok(/G3 PASS/.test(g3(ev("ok.txt", `# probe at ${head} (clean)\nALL PASS\n# exit code: 0\n`))), "G3: evidence at HEAD, ALL PASS, exit 0 passes");
  ok(/G3 PASS/.test(g3(ev("short.txt", `# probe at ${head.slice(0, 7)} (clean)\nALL PASS\n# exit code: 0\n`))), "G3: a short sha after 'at' resolves");
  ok(/G3 FAIL/.test(g3(ev("fail.txt", `# probe at ${head}\n  FAIL c D1\nALL PASS\n# exit code: 0\n`))), "G3: a FAIL line fails");
  ok(/G3 FAIL/.test(g3(ev("noexit.txt", `# probe at ${head}\nALL PASS\n# exit code: 1\n`))), "G3: exit code 1 fails");
  ok(/G3 FAIL/.test(g3(ev("nocommit.txt", "# probe\nALL PASS\n# exit code: 0\n"))), "G3: no tested commit fails");
  ok(/G3 FAIL/.test(g3(join(T, "absent.txt"))), "G3: a required evidence file that is absent fails");
  {   // a tested commit whose exercised paths differ from HEAD: the commit before wit-model's last change
    const last = spawnSync("git", ["log", "-1", "--format=%H", "--", "wit-model"], { cwd: ROOT, encoding: "utf8" }).stdout.trim();
    const before = last && spawnSync("git", ["rev-parse", "--verify", "--quiet", `${last}^`], { cwd: ROOT, encoding: "utf8" }).stdout.trim();
    if (before) ok(/G3 FAIL/.test(g3(ev("old.txt", `# probe at ${before}\nALL PASS\n# exit code: 0\n`)))
      && /changed since/.test(gates(["--manifest", g3m, "--deny-probe", join(T, "old.txt")]).stdout), "G3: exercised paths changed since the tested commit fails");
  }

  // ---- 3. --live is refused while a gate fails; nothing is launched -----------------------------------------------------
  r = run(LW, ["--live", "--out-root", join(T, "live-out")]);
  ok(r.status === 2 && /!= the manifest's out_root/.test(r.stderr) && !existsSync(join(T, "live-out")), "S1: --live with another --out-root is refused");
  r = run(LW, ["--live", "--cap", String(MANIFEST.cap_usd + 1)]);
  ok(r.status === 2 && /exceeds the manifest's cap_usd/.test(r.stderr), "S2: --live --cap above the manifest's cap_usd is refused");
  r = run(LW, ["--live", "--manifest", writeManifest("m-live.json", (m) => m)]);
  ok(r.status === 2 && /only committed inputs: .*outside the repository|not tracked/.test(r.stderr), "S3: --live with an untracked manifest is refused");
  r = run(LW, ["--live", "--deny-probe", join(T, "ok.txt")]);
  ok(r.status === 2 && /only committed inputs/.test(r.stderr), "S3: --live with an untracked --deny-probe file is refused");
  const liveRoot = resolve(ROOT, MANIFEST.out_root), hadRoot = existsSync(liveRoot);
  const rootList = hadRoot ? readdirSync(liveRoot).join() : null;
  r = run(LW, ["--live"]);
  // refused by S3 while the manifest is uncommitted, else by the gates (G6 at least: no attestation is given)
  ok(r.status === 2 && (/preflight gate\(s\) failed: .*G6/.test(r.stderr) && /Nothing was launched/.test(r.stderr) || /only committed inputs/.test(r.stderr))
    && existsSync(liveRoot) === hadRoot && (!hadRoot || readdirSync(liveRoot).join() === rootList),
    "--live without the credit-limit attestation is refused before any lock, pool or run manifest");
  {   // S4: a held wave lock refuses a second launcher (dry-run here; the lock is the same code path)
    const LK = join(T, "locked"); mkdirSync(LK, { recursive: true });
    writeFileSync(join(LK, ".launch_wave.lock"), JSON.stringify({ pid: 2147483646, host: hostname(), started: "x" }) + "\n");
    r = run(LW, ["--dry-run", "--sample", "1", "--blocks", "zi-informed", "--substrates", "c-native", "--out-root", LK]);
    ok(r.status === 2 && /\.launch_wave\.lock exists/.test(r.stderr) && /not running/.test(r.stderr) && existsSync(join(LK, ".launch_wave.lock"))
      && !existsSync(join(LK, "main")), "S4: a wave lock refuses a second launcher before any pool (stale lock kept)");
  }

  // ---- 4. paid_schelling: prior charges in --out count toward --cap on resume (a) ---------------------------------------
  const U10 = 10 * maxCallReserveUSD(BATTERY_MODELS.find((x) => x.key === "mistral-nemo"), 32768);
  const PO = join(T, "pool-prior");
  mkdirSync(PO, { recursive: true });
  const row = (o) => JSON.stringify({ substrate: "c-native", model: "mistral-nemo", seed: 0, accepted: 0, ...o });
  writeFileSync(join(PO, "runs.jsonl"), [row({ cost: 0.01, unsettled: 0.002, error: "x" }), row({ seed: 1, cost: 0, cost_status: "unknown", charged_upper_bound: 0.005, error: "killed" })].join("\n") + "\n");
  writeFileSync(`${PO}.charges-fallback.jsonl`, row({ seed: 2, cost: 0, charged_upper_bound: 0.003, error: "y" }) + "\n" + row({ stub_backend: "hash", cost: 5 }) + "\n{truncated\n");
  const ps = priorSpend(PO);
  ok(Math.abs(ps.total - 0.02) < 1e-12 && ps.unparsed === 1 && ps.fallback.stubRows === 1, `priorSpend: runs + fallback, stub rows skipped, unparseable counted (${JSON.stringify(ps)})`);
  const pool = (args) => run(PS, ["--out", PO, "--substrates", "c-native", "--models", "mistral-nemo", "--ticks", "5", "--percell", "10", ...args], { BATTERY_PAID_TEST_CHILD: "crash" });
  r = pool(["--seeds", "2", "--cap", "0.015"]);
  ok(r.status === 2 && /prior charges recorded for/.test(r.stderr) && /= \$0\.0200/.test(r.stderr) && /UNPARSEABLE/.test(r.stderr),
    "paid_schelling: prior charges >= --cap refused before any cell, with the breakdown");
  r = pool(["--seeds", "2", "--cap", String(0.02 + 1.5 * U10), "--plan-only"]);
  let pp = null; try { pp = JSON.parse(r.stdout.trim()); } catch {}
  ok(pp && Math.abs(pp.prior_usd - 0.02) < 1e-9, "paid_schelling --plan-only reports prior_usd");
  const before = readFileSync(join(PO, "runs.jsonl"), "utf8").trim().split("\n").length;
  r = pool(["--seeds", "2", "--cap", String(0.02 + 1.5 * U10), "--concurrency", "2"]);
  const after = readFileSync(join(PO, "runs.jsonl"), "utf8").trim().split("\n").length;
  ok(r.status === 0 && /prior charges in --out \(counted toward --cap\): actual \$0\.0100 \+ charged upper bounds \+ unsettled \$0\.0100 = \$0\.0200/.test(r.stdout),
    "paid_schelling: the prior-charge breakdown is printed at start");
  ok(after - before === 1 && /GLOBAL CAP/.test(r.stdout) && /1 cell\(s\) not launched/.test(r.stdout) && /\$0\.0200 prior in --out/.test(r.stdout),
    `paid_schelling: prior + U fits under the cap, prior + 2U does not: 1 of 2 cells launched (${after - before})`);
  r = pool(["--seeds", "2", "--cap", "1", "--stub", "hash"], {});
  ok(r.status === 2 && /live row/.test(r.stderr), "a stub pool into an --out with live rows is still refused");

  // ---- 5. result rows carry accuracy_source / accuracy_basis, appended last (b) -----------------------------------------
  const cellRow = (args) => { const x = run(PC, ["--model", "mistral-nemo", "--ticks", "5", "--seed", "1", ...args], { BATTERY_STUB_BACKEND: "last" });
    try { return JSON.parse(x.stdout.trim().split("\n").pop()); } catch { return null; } };
  const cases = [
    { args: ["--substrate", "c-native", "--seam", "schelling"], src: "port-reported", basis: SCHELLING_ACCURACY_BASIS },
    { args: ["--substrate", "python-askline", "--seam", "sugarscape"], src: "port-reported", basis: "rule" },
    { args: ["--substrate", "c-wasm-cmd", "--seam", "zi"], src: "port-reported", basis: "take" },
    { args: ["--substrate", "c-wasm-inguest", "--seam", "sugarscape"], src: "guest-reported", basis: "rule" },
    { args: ["--substrate", "c-wasm-actuator", "--seam", "schelling"], src: "host-computed", basis: SCHELLING_ACCURACY_BASIS },
  ];
  for (const c of cases) {
    // Required fields only, and "appended": after `unsettled` (the last field paid_cell emitted before 1(b); it follows
    // the historical fields and the P0-NAMES stamps). Other sessions may append more
    // fields later (e.g. finish_reason), so the exact field list is not asserted.
    const x = cellRow(c.args), keys = x ? Object.keys(x) : [];
    const appended = keys.indexOf("accuracy_source") > keys.indexOf("unsettled") && keys.indexOf("accuracy_basis") > keys.indexOf("accuracy_source")
      && keys.indexOf("unsettled") > keys.indexOf("accuracy_kind");
    ok(x && !x.error && x.accuracy_source === c.src && x.accuracy_basis === c.basis && appended
      && x.accuracy_kind === (c.args[3] === "zi" ? "take" : "rule") && !("anomaly" in x),
      `${c.args[1]}/${c.args[3]}: accuracy_source ${c.src}, accuracy_basis ${c.basis}, appended last, accuracy_kind unchanged (${x && x.accuracy_source}/${x && x.accuracy_basis}; ${x && x.error})`);
  }

  // ---- 6. END lines: the LAST one wins and more than one is counted (coordinator item 2) ----------------------------------
  const backend = { answer: () => "0" };
  const two = "process.stdout.write('END a=1 b=2\\nEND a=3\\n')";
  let e = await runNativeAugmented(process.execPath, ["-e", two, "--"], backend);
  ok(e.endLines === 2 && e.metrics.a === 3 && !("b" in e.metrics), `END: two END lines -> endLines 2, metrics from the last only (${JSON.stringify(e.metrics)})`);
  e = await runNativeAugmented(process.execPath, ["-e", "process.stdout.write('END a=1 b=2\\n')", "--"], backend);
  ok(e.endLines === 1 && e.metrics.a === 1 && e.metrics.b === 2, "END: one END line -> unchanged metrics");

  // ---- 7. a small stub dry run through the launcher ---------------------------------------------------------------------
  if (!process.argv.includes("--no-dry")) {
    const subs = resolveWasmtime() ? "c-native,c-wasm-cmd" : "c-native";
    const DO = join(T, "dry");
    r = run(LW, ["--dry-run", "--sample", "1", "--blocks", "zi-informed,schelling-contentless", "--substrates", subs, "--out-root", DO], {}, { timeout: 900000 });
    const want = subs.includes("cmd") ? 2 * 4 * 2 + 1 : 4 * 2 + 1;   // main: 2 blocks x subs x 4 models; r1min: zi x c-native x gpt
    ok(r.status === 0 && new RegExp(`dispatched OK: ${want}/${want}; problems 0`).test(r.stdout) && /DRY RUN PASS/.test(r.stdout),
      `dry run: every substrate x block x model dispatched in stub mode (${(r.stdout.match(/dispatched OK: \S+/) || [""])[0]})`);
    ok(/dispatch cross-check: paid_schelling --plan-only reproduces the manifest cells/.test(r.stdout), "dry run: paid_schelling's plan reproduces the manifest cells");
    const rm = existsSync(DO) ? readdirSync(DO).filter((f) => f.startsWith("run-manifest-")) : [];
    let man = null; try { man = JSON.parse(readFileSync(join(DO, rm[0]), "utf8")); } catch {}
    ok(man && man.gates.G7.ok && man.accuracy_labels["schelling-contentless|c-native"].accuracy_basis === SCHELLING_ACCURACY_BASIS
      && man.dry_run && man.dry_run.problems.length === 0 && man.gates.G6.stubbed === true, "dry run: run manifest records gates, labels and the dry-run result");
    // metadata (manifest "metadata": true): every pool's LIVE argv carries --metadata (and no --stub); the dry run records
    // the setting but keeps stub behaviour (no stub row carries receipts)
    ok(MANIFEST.metadata === true && man && man.metadata && man.metadata.enabled === true && man.metadata.applied_to_pools === false
      && man.pools.length > 0 && man.pools.every((p) => p.live_argv.includes("--metadata") && !p.live_argv.includes("--stub")),
      `metadata: live pool args include --metadata (${man && man.pools.map((p) => p.live_argv.includes("--metadata")).join(",")})`);
    const dryRows = ["main/zi-informed", "main/schelling-contentless"].flatMap((d) => { const f = join(DO, d, "runs.jsonl");
      return existsSync(f) ? readFileSync(f, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l)) : []; });
    ok(dryRows.length > 0 && dryRows.every((x) => x.stub_backend && !("receipts" in x) && !("provider_pin" in x)),
      `metadata: dry-run stub rows unchanged (no receipts, ${dryRows.length} rows)`);
    const DF = join(T, "dry-nometa");
    r = run(LW, ["--dry-run", "--sample", "1", "--blocks", "zi-informed", "--substrates", "c-native", "--out-root", DF,
      "--manifest", writeManifest("m-nometa.json", (m) => ({ ...m, metadata: false }))], {}, { timeout: 900000 });
    const rmF = existsSync(DF) ? readdirSync(DF).filter((f) => f.startsWith("run-manifest-")) : [];
    let manF = null; try { manF = JSON.parse(readFileSync(join(DF, rmF[0]), "utf8")); } catch {}
    ok(r.status === 0 && manF && manF.metadata.enabled === false && manF.pools.every((p) => !p.live_argv.includes("--metadata")),
      "metadata: \"metadata\": false -> no --metadata in the live argv");
  }
  {   // a non-boolean "metadata" is refused; paid_schelling forwards --metadata to live children only
    const rb = run(LW, ["--plan", "--manifest", writeManifest("m-badmeta.json", (m) => ({ ...m, metadata: "yes" }))]);
    ok(rb.status === 2 && /"metadata" must be true or false/.test(rb.stderr), "metadata: a non-boolean manifest value is refused");
    const pp = (extra) => { const x = spawnSync(process.execPath, [resolve(HERE, "paid_schelling.mjs"), "--out", join(T, "pp-meta"), "--substrates", "c-native",
      "--models", "mistral-nemo", "--seeds", "1", "--cap", "1", "--plan-only", ...extra], { cwd: ROOT, env: env(), encoding: "utf8" });
      try { return JSON.parse(x.stdout.trim().split("\n").pop()); } catch { return null; } };
    const live = pp(["--metadata"]), stub = pp(["--metadata", "--stub", "hash"]), none = pp([]);
    ok(live && live.metadata === true && stub && stub.metadata === false && none && none.metadata === false,
      "metadata: paid_schelling --plan-only reports --metadata forwarded for a live pool only");
  }

  // ---- 8. known-zero (model, seam) pairs: resume rule (paid_schelling) and manifest field (launch_wave) ------------------
  {   // fabricated rows in a temp --out; --plan-only lists the cells a resume would (re-)run. Zero spend: nothing runs.
    const KO = join(T, "kz-out"); mkdirSync(KO, { recursive: true });
    const kzRow = (o) => JSON.stringify({ substrate: "c-native", model: "jev-1.13", seam: "zi", accepted: 0, format_ok: 0, llm_calls: 400, cost: 0.001, unsettled: 0, error: null, ...o });
    writeFileSync(join(KO, "runs.jsonl"), [
      kzRow({ seed: 0 }),                                          // known-zero, error-free, made calls -> done
      kzRow({ seed: 1, error: "watchdog: killed" }),               // errored -> re-run
      kzRow({ seed: 2, llm_calls: 0 }),                            // no call reached the backend -> re-run
      kzRow({ seed: 3, seam: "schelling" }),                       // a row of another seam -> re-run
      kzRow({ seed: 4, llm_calls: "400" }),                        // non-numeric llm_calls -> re-run
      kzRow({ seed: 0, model: "mistral-nemo" }),                   // NOT declared, 0 accepted -> re-run (contamination rule)
      kzRow({ seed: 1, model: "mistral-nemo", accepted: 3 }),      // control: accepted > 0 -> done
      kzRow({ seed: 5 }), kzRow({ seed: 5, accepted: 2 }),         // done by accepted > 0, not counted as known-zero done
    ].join("\n") + "\n");
    const kzPlan = (extra, out = KO, envx = {}) => { const x = run(PS, ["--out", out, "--seam", "zi", "--substrates", "c-native", "--models", "jev-1.13,mistral-nemo",
      "--seeds", "6", "--cap", "1", "--plan-only", ...extra], envx);
      let j = null; try { j = JSON.parse(x.stdout.trim().split("\n").pop()); } catch {} return { ...x, plan: j }; };
    const cellsOf = (p) => p ? p.cells.map((c) => `${c.m}/${c.seed}`).sort().join(" ") : null;
    let k = kzPlan(["--known-zero", "jev-1.13"]);
    ok(k.status === 0 && cellsOf(k.plan) === "jev-1.13/1 jev-1.13/2 jev-1.13/3 jev-1.13/4 mistral-nemo/0 mistral-nemo/2 mistral-nemo/3 mistral-nemo/4 mistral-nemo/5"
      && k.plan.known_zero_done === 1 && JSON.stringify(k.plan.known_zero) === '[{"model":"jev-1.13","seam":"zi"}]',
      `known-zero: jev zi row with llm_calls > 0 done; error / llm_calls 0 / other seam / non-numeric llm_calls re-run; undeclared mistral 0-accepted re-runs (${cellsOf(k.plan)})`);
    k = kzPlan([]);
    ok(k.status === 0 && cellsOf(k.plan).split(" ").filter((c) => c.startsWith("jev")).length === 5 && !cellsOf(k.plan).includes("jev-1.13/5") && k.plan.known_zero_done === 0 && k.plan.known_zero.length === 0,
      "known-zero: without --known-zero every 0-accepted jev row re-runs (prior rule)");
    k = kzPlan(["--known-zero", "gpt-5-nano"]);
    ok(k.status === 2 && /not in this pool's --models: gpt-5-nano/.test(k.stderr), "known-zero: a model outside the pool's --models is refused");
    k = kzPlan(["--known-zero"]);
    ok(k.status === 2 && /--known-zero needs/.test(k.stderr), "known-zero: --known-zero without a value is refused");
    k = kzPlan(["--known-zero", "jev-1.13,,mistral-nemo"]);
    ok(k.status === 2 && /empty model entry/.test(k.stderr), "known-zero: an empty model entry is refused");
    k = kzPlan(["--known-zero", "jev-1.13,jev-1.13"]);
    ok(k.status === 2 && /twice/.test(k.stderr), "known-zero: a duplicated model is refused");
    {   // a stub row is never done: a stub pool plans every cell, and a stub row in a live --out refuses the live pool
      const SO = join(T, "kz-stub"); mkdirSync(SO, { recursive: true });
      writeFileSync(join(SO, "runs.jsonl"), kzRow({ seed: 0, stub_backend: "last", cost: 0 }) + "\n");
      const st = kzPlan(["--known-zero", "jev-1.13", "--stub", "last"], SO);
      const lv = kzPlan(["--known-zero", "jev-1.13"], SO);
      ok(st.status === 0 && st.plan.cells.length === 12 && st.plan.known_zero_done === 0 && lv.status === 2 && /stub row/.test(lv.stderr),
        `known-zero: a stub row is never done (stub plan ${st.plan && st.plan.cells.length}/12; live pool on it refused)`);
    }
    // a live pool (crash test children; no paid_cell) prints the known-zero pairs in its header
    const HO = join(T, "kz-header"); mkdirSync(HO, { recursive: true });
    writeFileSync(join(HO, "runs.jsonl"), kzRow({ seed: 0 }) + "\n");
    k = run(PS, ["--out", HO, "--seam", "zi", "--substrates", "c-native", "--models", "jev-1.13", "--seeds", "1", "--cap", "1", "--known-zero", "jev-1.13"],
      { BATTERY_PAID_TEST_CHILD: "crash" });
    ok(k.status === 0 && /known-zero \(model, seam\) pairs: jev-1\.13 on zi .*1 cell\(s\) counted done/.test(k.stdout) && /0 cells to run/.test(k.stdout),
      "known-zero: the pool header names the pairs; the done cell is not re-run");

    // launch_wave: strict validation of the manifest field (refused before any mode runs)
    const kzM = (kz) => writeManifest(`m-kz-${Math.random().toString(36).slice(2)}.json`, (m) => ({ ...m, known_zero: kz }));
    const EV = "report #16: jev scores 0.000 on zi";
    const bad = [
      ["not an array", { model: "jev-1.13", seam: "zi", evidence: EV }, /must be an array/],
      ["an entry that is not an object", ["jev-1.13"], /must be an object/],
      ["an unknown model", [{ model: "jev-9", seam: "zi", evidence: EV }], /unknown model "jev-9"/],
      ["an unknown seam", [{ model: "jev-1.13", seam: "zx", evidence: EV }], /unknown seam "zx"/],
      ["a missing evidence", [{ model: "jev-1.13", seam: "zi" }], /"evidence" must be a non-empty string/],
      ["an empty evidence", [{ model: "jev-1.13", seam: "zi", evidence: " " }], /"evidence" must be a non-empty string/],
      ["an unknown field", [{ model: "jev-1.13", seam: "zi", evidence: EV, seeds: [0] }], /unknown field\(s\) seeds/],
      ["a duplicate pair", [{ model: "jev-1.13", seam: "zi", evidence: EV }, { model: "jev-1.13", seam: "zi", evidence: EV }], /duplicate pair/],
      ["a pair that matches no pool", [{ model: "gpt-5-nano", seam: "schelling", evidence: EV }], /matches no pool/],
    ];
    for (const [what, kz, re] of bad) {
      const x = run(LW, ["--plan", "--manifest", kzM(kz)]);
      ok(x.status === 2 && re.test(x.stderr), `known_zero: ${what} is refused (${x.stderr.trim().slice(0, 90)})`);
    }
    const GOOD = kzM([{ model: "jev-1.13", seam: "zi", evidence: EV }]);
    const x = run(LW, ["--plan", "--manifest", GOOD]);
    let pj = null; try { pj = JSON.parse(x.stdout.trim().split("\n").pop()); } catch {}
    ok(x.status === 0 && pj && pj.pools.every((p) => JSON.stringify(p.known_zero) === (p.out === "main/zi-informed" ? '["jev-1.13"]' : "[]"))
      && /known-zero \(model, seam\) pairs: jev-1\.13 on zi/.test(x.stdout),
      "known_zero: a valid pair applies to main/zi-informed only (r1min/zi-informed has no jev)");
    const y = run(LW, ["--plan"]);
    ok(y.status === 0 && /known-zero \(model, seam\) pairs: none/.test(y.stdout), "known_zero: absent in the lean-2026-10 manifest -> none (prior behaviour)");
    if (!process.argv.includes("--no-dry")) {   // dispatch: the zi pool gets --known-zero; the plan-only cross-check passes
      const DK = join(T, "dry-kz");
      const d = run(LW, ["--dry-run", "--sample", "1", "--blocks", "zi-informed,schelling-contentless", "--substrates", "c-native", "--out-root", DK, "--manifest", GOOD], {}, { timeout: 900000 });
      const rmK = existsSync(DK) ? readdirSync(DK).filter((f) => f.startsWith("run-manifest-")) : [];
      let mk = null; try { mk = JSON.parse(readFileSync(join(DK, rmK[0]), "utf8")); } catch {}
      const argvOf = (out) => { const p = mk && mk.pools.find((q) => q.out.endsWith(out)); return p ? p.live_argv : null; };
      const zi = argvOf("main/zi-informed"), sc = argvOf("main/schelling-contentless"), r1 = argvOf("r1min/zi-informed");
      ok(d.status === 0 && /dispatch cross-check: paid_schelling --plan-only reproduces/.test(d.stdout)
        && zi && zi[zi.indexOf("--known-zero") + 1] === "jev-1.13" && sc && !sc.includes("--known-zero") && r1 && !r1.includes("--known-zero")
        && mk.known_zero.length === 1 && mk.known_zero[0].evidence === EV,
        `known_zero: dry run passes the cross-check; only main/zi-informed's argv has --known-zero jev-1.13; run manifest records the pair (exit ${d.status})`);
    }
  }

  ok(!existsSync(MARK), "tripwire: curl never ran");
} finally {
  rmSync(T, { recursive: true, force: true });   // includes pool-prior.charges-fallback.jsonl (a sibling inside T)
}
console.log(`\ntest_launch_wave: ${passes} pass, ${fails} fail`);
process.exit(fails ? 1 : 0);
