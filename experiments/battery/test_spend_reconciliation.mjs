// experiments/battery/test_spend_reconciliation.mjs — the wave spend reconciliation (reconcile_spend.mjs writes it,
// prior_spend.mjs reads it, launch_wave/paid_schelling print it). 2026-10-04; tmp/by-week/2026-W40/wave-spend-reconciliation.plan.md.
//
// Reader: @security / @code-hygiene re-checking the cap accounting. OFFLINE and ZERO SPEND: every run has a fake `curl`
// and a fake `pgrep` first on PATH (curl records its argv/stdin and either fails or prints a canned body; it never touches
// the network), OpenRouter-named variables are scrubbed, the key is never read (BATTERY_RECONCILE_TEST_RESPONSE skips the
// key read and curl; BATTERY_RECONCILE_TEST_KEY replaces the key read with a fake value), every hook is honoured only for
// an out_root outside the repo, and the only paid_schelling pool runs under BATTERY_PAID_TEST_CHILD=crash (no backend).
// Usage: node experiments/battery/test_spend_reconciliation.mjs     Exit 0 all pass, 1 any failure.
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, mkdirSync, writeFileSync, readFileSync, chmodSync, rmSync, utimesSync, appendFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { waveSpend, priorSpend, loadReconciliation, RECON_FILE } from "./prior_spend.mjs";
import { BATTERY_MODELS, maxCallReserveUSD } from "./openrouter_backend.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const RS = resolve(HERE, "reconcile_spend.mjs"), LW = resolve(HERE, "launch_wave.mjs"), PS = resolve(HERE, "paid_schelling.mjs");
const REAL = JSON.parse(readFileSync(resolve(HERE, "waves/lean-2026-10.json"), "utf8"));
let fails = 0, passes = 0;
const ok = (c, msg) => { if (c) passes++; else { fails++; console.log("FAIL " + msg); } return !!c; };
const near = (a, b) => Math.abs(a - b) < 1e-9;

const T = mkdtempSync(join(tmpdir(), "ba-recon-test-"));
const BIN = join(T, "bin"); mkdirSync(BIN);
const CURL_ARGS = join(T, "CURL_ARGS"), CURL_STDIN = join(T, "CURL_STDIN");
writeFileSync(join(BIN, "curl"), `#!/bin/sh\necho "$@" >> "${CURL_ARGS}"\ncat > "${CURL_STDIN}"\n`
  + `if [ "$FAKE_CURL" = ok ]; then printf '%s' "$FAKE_CURL_BODY"; exit 0; fi\nexit 7\n`);
writeFileSync(join(BIN, "pgrep"), `#!/bin/sh\nif [ "$FAKE_PGREP" = match ]; then echo 4242; exit 0; fi\nif [ "$FAKE_PGREP" = error ]; then exit 3; fi\nexit 1\n`);
chmodSync(join(BIN, "curl"), 0o755); chmodSync(join(BIN, "pgrep"), 0o755);
const baseEnv = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/openrouter|api[_-]?key/i.test(k) && !/^(BATTERY_|FAKE_)/.test(k)));
const run = (script, args, extra = {}) => spawnSync(process.execPath, [script, ...args],
  { cwd: ROOT, env: { ...baseEnv, PATH: `${BIN}:${process.env.PATH}`, ...extra }, encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });

// A temp wave: the real manifest with out_root in T. One stopped live launch on 2026-10-04 (UTC).
const OR = join(T, "wave"), WAVE = join(T, "wave.json");
const writeWave = (path, patch) => { writeFileSync(path, JSON.stringify(patch({ ...structuredClone(REAL), out_root: OR }), null, 1)); return path; };
writeWave(WAVE, (m) => m);
const POOLS = REAL.parts.flatMap((p) => p.blocks.map((b) => `${p.name}/${b}`));
const P1 = join(OR, "main/schelling-contentless"), RUNS = join(P1, "runs.jsonl"), FB = `${P1}.charges-fallback.jsonl`;
const RM = join(OR, "run-manifest-2026-10-04T015436060Z.json");
const LAUNCH = "2026-10-04T01:54:36.060Z", LASTWRITE = new Date("2026-10-04T02:02:38Z"), BIRTH = "2026-10-04T01:55:00Z";
const row = (o) => JSON.stringify({ substrate: "c-native", model: "mistral-nemo", seed: 0, accepted: 0, ...o });
const touch = () => { for (const f of [RUNS, FB]) if (existsSync(f)) utimesSync(f, LASTWRITE, LASTWRITE); };
function setup() {
  rmSync(OR, { recursive: true, force: true }); mkdirSync(P1, { recursive: true });
  writeFileSync(RM, JSON.stringify({ mode: "live", started: LAUNCH, finished: "2026-10-04T02:02:38.457Z" }));
  writeFileSync(join(OR, "run-manifest-dry.json"), JSON.stringify({ mode: "dry-run", started: "2026-09-30T00:00:00Z" }));   // ignored (not live)
  writeFileSync(RUNS, [row({ seed: 1, cost: 0.05, error: null, accepted: 400 }), row({ seed: 2, cost: 0, cost_status: "unknown", charged_upper_bound: 14.0, error: "killed" }),
    row({ seed: 3, cost: 0.0065, unsettled: 0.75, error: "x" })].join("\n") + "\n");
  writeFileSync(FB, row({ seed: 4, cost: 0, charged_upper_bound: 0.25, error: "y" }) + "\n");
  touch();
}
const ACTUAL = 0.0565, RECORDED = 0.05 + 14.0 + 0.0065 + 0.75 + 0.25;   // 15.0565
let respN = 0;
const resp = (o) => { const p = join(T, `resp-${respN++}.json`); writeFileSync(p, typeof o === "string" ? o : JSON.stringify(o)); return p; };
// One reconcile run under the response hook. opts: x (usage_daily), byok, body (raw), now (clock; "a,b" sequence), env (extra), wave.
const rec = (args, { x = 0.3, byok, body = null, now = "2026-10-04T03:00:00Z", env = {}, wave = WAVE } = {}) => run(RS, ["--wave", wave, ...args],
  { [`BATTERY_RECONCILE_TEST_RESPONSE`]: resp(body ?? { data: { label: "k", usage_daily: x, usage: 99, ...(byok !== undefined ? { byok_usage_daily: byok } : {}) } }),
    BATTERY_RECONCILE_TEST_NOW: now, BATTERY_RECONCILE_TEST_BIRTHTIME: BIRTH, ...env });
const reconLines = () => existsSync(join(OR, RECON_FILE)) ? readFileSync(join(OR, RECON_FILE), "utf8").trim().split("\n").filter(Boolean) : [];
const pendingLines = () => { const p = join(OR, "spend-reconciliation.pending.jsonl"); return existsSync(p) ? readFileSync(p, "utf8").trim().split("\n").filter(Boolean) : []; };
const noLock = () => !existsSync(join(OR, ".launch_wave.lock"));
const stripTestHook = () => { const p = join(OR, RECON_FILE);
  writeFileSync(p, reconLines().map((l) => { const o = JSON.parse(l); delete o.test_hook; return JSON.stringify(o); }).join("\n") + "\n"); };

try {
  // ---- 1. two readings, then --apply (S3) ---------------------------------------------------------------------------------
  setup();
  let w = waveSpend(OR, POOLS);
  ok(w.recon.status === "none" && near(w.total, RECORDED), `no reconciliation: the full recorded spend counts (${w.total})`);
  let r = rec([], { byok: 0 });
  ok(r.status === 0 && /^DRY: reading recorded/m.test(r.stdout) && /TEST HOOK/.test(r.stdout) && !reconLines().length && pendingLines().length === 1,
    `dry run: records a pending reading, writes no record (${r.stderr})`);
  ok(/byok_usage_daily 0/.test(r.stdout) && noLock(), "dry run: prints byok_usage_daily; releases the launcher lock it held");
  let would = null; try { would = JSON.parse(r.stdout.trim().split("\n").pop()); } catch {}
  const C1 = would && would.covers["main/schelling-contentless"];
  ok(would && would.observed_usd === 0.3 && would.utc_day === "2026-10-04" && near(would.replaced_usd, RECORDED) && near(would.covered_actual_usd, ACTUAL)
    && C1.runs_lines === 3 && C1.fallback_lines === 1 && /^[0-9a-f]{64}$/.test(C1.runs_sha256) && Object.keys(would.covers).length === 1
    && would.source === "openrouter /api/v1/key usage_daily" && /upper bound/.test(would.scope_note) && would.test_hook === true, "dry run: the record's fields");
  const P0 = JSON.parse(pendingLines()[0]);
  ok(P0.usage_daily === 0.3 && P0.byok_usage_daily === 0 && P0.ts === "2026-10-04T03:00:00.000Z" && /^[0-9a-f]{64}$/.test(P0.covers_sha256), "the pending reading's fields");
  const refused = (res, re, msg) => ok(res.status === 2 && re.test(res.stderr) && reconLines().length === 0 && noLock(), `${msg} (${res.stderr.trim().slice(0, 200)})`);
  refused(rec(["--apply"], { byok: 0, now: "2026-10-04T03:05:00Z" }), /usage still settling; run dry again later/, "S3: --apply with a reading younger than 600 s -> settling");
  refused(rec(["--apply"], { x: 0.31, byok: 0, now: "2026-10-04T03:11:00Z" }), /usage still settling.*0\.31 != .*0\.3/, "S3: --apply whose fresh reading differs -> settling");
  ok(pendingLines().length === 2, "S3: the differing fresh reading is recorded");
  const runsBefore = readFileSync(RUNS, "utf8");
  r = rec(["--apply"], { x: 0.31, byok: 0, now: "2026-10-04T03:22:00Z" });
  ok(r.status === 0 && /APPLIED/.test(r.stdout) && /TEST record/.test(r.stdout) && reconLines().length === 1 && noLock(), `S3: an equal reading >= 600 s later -> ONE record (${r.stderr})`);
  ok(JSON.parse(reconLines()[0]).earlier_reading_ts === "2026-10-04T03:11:00.000Z", "the record names the earlier reading");
  ok(readFileSync(RUNS, "utf8") === runsBefore, "--apply never edits runs.jsonl");
  w = waveSpend(OR, POOLS);
  ok(w.recon.status === "invalid" && /test_hook/.test(w.recon.why) && near(w.total, RECORDED), `S6: the reader rejects a test_hook record (${w.recon.why})`);
  stripTestHook();
  w = waveSpend(OR, POOLS);
  ok(w.recon.status === "valid" && near(w.total, 0.31) && near(w.unreconciled, RECORDED), `reconciliation lowers the counted spend to X (${w.total})`);
  { setup(); writeFileSync(join(OR, RECON_FILE), "{partial");   // a torn earlier append: the new record joins that line
    rec([], { now: "2026-10-04T04:00:00Z" });
    const rj = rec(["--apply"], { now: "2026-10-04T04:11:00Z" });
    ok(rj.status === 2 && /appended, but the reader does not accept it \(latest record does not parse\)/.test(rj.stderr) && reconLines().length === 1
      && waveSpend(OR, POOLS).recon.status === "invalid" && noLock(), `post-append reader rejection -> refused, the record is ignored (${rj.stderr.trim().slice(0, 160)})`);
    setup(); rec([], { x: 0.31 }); const ra = rec(["--apply"], { x: 0.31, now: "2026-10-04T03:11:00Z" }); stripTestHook();
    ok(ra.status === 0 && waveSpend(OR, POOLS).recon.status === "valid", "re-established a valid reconciliation"); }

  // later rows count by the normal rule; uncovered pools count in full
  appendFileSync(RUNS, row({ seed: 5, cost: 0.01, charged_upper_bound: 0.5, error: "z" }) + "\n");
  appendFileSync(FB, row({ seed: 6, cost: 0, unsettled: 0.02, error: "w" }) + "\n");
  mkdirSync(join(OR, "main/zi-informed"), { recursive: true });
  writeFileSync(join(OR, "main/zi-informed/runs.jsonl"), row({ cost: 0.1 }) + "\n");
  w = waveSpend(OR, POOLS);
  ok(w.recon.status === "valid" && near(w.total, 0.31 + 0.53 + 0.1) && near(w.unreconciled, RECORDED + 0.53 + 0.1), `counted = X + later rows + uncovered pools (${w.total})`);
  ok(near(priorSpend(P1).total, RECORDED + 0.53), "a pool's own prior (priorSpend) is never reduced by the reconciliation");

  // ---- 2. both tools print it ----------------------------------------------------------------------------------------------
  r = run(LW, ["--plan", "--manifest", WAVE]);
  ok(r.status === 0 && /wave spend counted on resume .*: \$0\.9400 of cap \$78/.test(r.stdout) && /spend reconciliation APPLIED .*observed \$0\.3100/.test(r.stdout),
    `launch_wave --plan prints the reconciled spend (${r.stdout.split("\n").filter((l) => /spend/.test(l)).join(" | ")})`);
  const U10 = 10 * maxCallReserveUSD(BATTERY_MODELS.find((x) => x.key === "mistral-nemo"), 32768);
  const full = priorSpend(P1).total;
  r = run(PS, ["--out", P1, "--substrates", "c-native", "--models", "mistral-nemo", "--ticks", "5", "--percell", "10", "--seeds", "1",
    "--cap", String(full + 1.5 * U10)], { BATTERY_PAID_TEST_CHILD: "crash" });
  ok(r.status === 0 && /wave spend reconciliation APPLIED.*\(covered pools only\)/.test(r.stdout) && /NOT applied to this pool's prior/.test(r.stdout)
    && new RegExp(`= \\$${full.toFixed(4).replace(".", "\\.")} \\(runs\\.jsonl`).test(r.stdout),
    `paid_schelling prints the wave reconciliation (covered pools only) and keeps its full prior (${r.status} ${r.stderr.slice(0, 200)})`);
  w = waveSpend(OR, POOLS);
  ok(w.recon.status === "valid" && near(w.total, 0.31 + 0.53 + 0.1 + U10), `the pool's new (crash-charged) row counts after the prefix (${w.total})`);

  // ---- 3. tampering / malformed records -> ignored (count everything) ---------------------------------------------------
  const good = readFileSync(RUNS, "utf8");
  writeFileSync(RUNS, good.replace('"cost":0.05', '"cost":0.04'));
  w = waveSpend(OR, POOLS);
  ok(w.recon.status === "invalid" && /sha256 mismatch/.test(w.recon.why) && near(w.total, w.unreconciled), `tampered covered prefix -> ignored, full count (${w.recon.why})`);
  writeFileSync(RUNS, good.split("\n").slice(1).join("\n"));
  w = waveSpend(OR, POOLS);
  ok(w.recon.status === "invalid" && near(w.total, w.unreconciled), "truncated/rewritten runs.jsonl -> ignored");
  writeFileSync(RUNS, good);
  ok(waveSpend(OR, POOLS).recon.status === "valid", "restored bytes -> valid again");
  const recPath = join(OR, RECON_FILE), recGood = readFileSync(recPath, "utf8");
  const R0 = JSON.parse(reconLines()[0]);
  const withLatest = (o) => writeFileSync(recPath, recGood + (typeof o === "string" ? o : JSON.stringify(o)) + "\n");
  withLatest("{partial"); ok(loadReconciliation(OR, POOLS).status === "invalid", "a latest line that does not parse -> ignored (no fallback to older records)");
  withLatest({ ...R0, observed_usd: -1 }); ok(/finite/.test(loadReconciliation(OR, POOLS).why), "negative observed_usd -> ignored");
  withLatest({ ...R0, observed_usd: 0.01 }); ok(/below the covered rows' recorded actual/.test(loadReconciliation(OR, POOLS).why), "hand-lowered observed_usd below actual -> ignored");
  withLatest({ ...R0, replaced_usd: 1 }); ok(/replaced_usd/.test(loadReconciliation(OR, POOLS).why), "replaced_usd inconsistent with the covered rows -> ignored");
  withLatest({ ...R0, covers: { ...R0.covers, "main/not-a-pool": R0.covers["main/schelling-contentless"] } });
  ok(/not a pool of this wave/.test(loadReconciliation(OR, POOLS).why), "a covered pool outside the wave -> ignored");
  withLatest({ ...R0, schema: "x" }); ok(loadReconciliation(OR, POOLS).status === "invalid", "wrong schema -> ignored");
  withLatest({ ...R0, test_hook: true }); ok(/test_hook/.test(loadReconciliation(OR, POOLS).why) && loadReconciliation(OR, POOLS, { acceptTestHook: true }).status === "valid",
    "S6: test_hook rejected by default; accepted only via the in-process option");
  writeFileSync(recPath, recGood);

  // ---- 4. refusals (nothing written, lock released) ------------------------------------------------------------------------
  setup();
  refused(run(RS, []), /--wave <manifest\.json> is required/, "missing --wave");
  refused(run(RS, ["--wave", join(T, "nope.json")]), /cannot read/, "unreadable --wave");
  refused(run(RS, ["--wave", writeWave(join(T, "w-schema.json"), (m) => ({ ...m, schema: "x" }))]), /wave schema "x"/, "wrong wave schema");
  refused(rec([], { wave: writeWave(join(T, "w-noroot.json"), (m) => ({ ...m, out_root: join(T, "missing-root") })) }), /does not exist/, "missing out_root");
  refused(rec([], { now: "not-a-time" }), /TEST_NOW is not a time/, "bad TEST_NOW");
  refused(run(RS, ["--wave", "experiments/battery/waves/lean-2026-10.json"], { BATTERY_RECONCILE_TEST_RESPONSE: resp({ data: { usage_daily: 0 } }) }),
    /hook is set but out_root is inside the repository/, "a test hook against the real wave's out_root");
  writeFileSync(join(OR, "run-manifest-bad.json"), "{nope"); refused(rec([]), /run manifest run-manifest-bad\.json does not parse/, "unparseable run manifest"); setup();
  rmSync(RM); refused(rec([]), /no live run manifest/, "no live run manifest (launch time unknown)"); setup();
  writeFileSync(RM, JSON.stringify({ mode: "live", started: LAUNCH, finished: "garbage" })); refused(rec([]), /finished is not a time/, "bad finished"); setup();
  writeFileSync(RM, JSON.stringify({ mode: "live", started: LAUNCH, finished: "2026-10-05T00:10:00Z" })); refused(rec([]), /finished .* UTC day 2026-10-05/, "finished on another UTC day"); setup();
  refused(rec([], { now: "2026-10-05T03:00:00Z" }), /UTC day 2026-10-04, the query is on 2026-10-05/, "query on a different UTC day than the launch");
  writeFileSync(RUNS, row({ cost: 0, stub_backend: undefined }) + "\n"); rmSync(FB); touch();
  refused(rec([]), /no recorded spend to replace/, "no recorded spend"); setup();
  { const old = new Date("2026-10-03T23:00:00Z"); utimesSync(RUNS, old, old); refused(rec([]), /not on the query's UTC day/, "a covered file last written on another UTC day"); setup(); }
  refused(rec([], { now: "2026-10-04T02:05:00Z" }), /wait 600 s/, "a write younger than the settle delay");
  refused(rec([], { env: { BATTERY_RECONCILE_TEST_BIRTHTIME: "2026-10-03T23:59:00Z" } }), /created \(birthtime\) 2026-10-03T23:59:00\.000Z, before 00:00 UTC 2026-10-04/, "B1: a covered file created before the query day");
  r = rec([], { env: { BATTERY_RECONCILE_TEST_BIRTHTIME: "unavailable" } });
  ok(r.status === 0 && /no birthtime for .*using ctime .*weaker bound/.test(r.stdout), `B1: no birthtime -> ctime fallback, said so (${r.stderr.slice(0, 120)})`); setup();
  refused(rec([], { byok: 0.5 }), /byok_usage_daily \$0\.5 > 0/, "S2: BYOK usage that day");
  refused(rec([], { byok: "x" }), /byok_usage_daily is "x", not a number/, "S2: a non-numeric byok_usage_daily");
  refused(rec([], { x: 0.05 }), /below the covered rows' recorded actual cost/, "X below the recorded actual");
  refused(rec([], { body: { data: { usage_daily: null } } }), /not a finite number/, "usage_daily missing");
  refused(rec([], { body: { error: { code: 401, message: "no auth" } } }), /is an error/, "an error response");
  refused(rec([], { body: "<html>" }), /not JSON/, "a non-JSON response");
  refused(rec([], { now: "2026-10-04T23:59:00Z,2026-10-05T00:00:01Z" }), /UTC day changed during the query/, "sequence clock: the UTC day changes during the query");
  refused(rec([], { env: { BATTERY_RECONCILE_TEST_APPEND_DURING: row({ seed: 9, cost: 1 }) + "\n" } }), /covered file changed during the query/, "a covered file changes during the query"); setup();
  appendFileSync(RUNS, '{"substrate":"c-native","cost":0.0'); touch(); refused(rec([]), /partial row/, "a partial trailing row"); setup();
  appendFileSync(RUNS, "{garbage}\n"); touch(); refused(rec([]), /unparseable/, "an unparseable covered line"); setup();
  refused(rec([], { env: { FAKE_PGREP: "match" } }), /battery\/provider process\(es\) running .*4242/, "S4: a running battery/curl process");
  refused(rec([], { env: { FAKE_PGREP: "error" } }), /cannot check running processes/, "S4: pgrep cannot run -> refused (fail-safe)");
  writeFileSync(join(OR, ".launch_wave.lock"), "{}\n");
  ok(rec([]).status === 2 && existsSync(join(OR, ".launch_wave.lock")) && reconLines().length === 0, "a launcher lock -> refused (and the foreign lock is kept)");
  rmSync(join(OR, ".launch_wave.lock")); writeFileSync(join(P1, ".paid_schelling.lock"), "{}\n");
  refused(rec(["--apply"]), /lock\(s\) present/, "a pool lock");
  const live = run(RS, ["--wave", WAVE, "--apply"]);   // NO hooks: the live path still refuses on a local check first
  refused(live, /lock\(s\) present/, "--apply without hooks: refused on the lock before the key read / GET");
  rmSync(join(P1, ".paid_schelling.lock"));
  ok(!existsSync(CURL_ARGS), "curl was never invoked by any of the above");

  // ---- 5. the curl path, with a fake key and a fake curl (S6) ----------------------------------------------------------------
  const keyRun = (env) => run(RS, ["--wave", WAVE], { BATTERY_RECONCILE_TEST_NOW: "2026-10-04T03:00:00Z", BATTERY_RECONCILE_TEST_BIRTHTIME: BIRTH, ...env });
  refused(keyRun({ BATTERY_RECONCILE_TEST_KEY: "__missing__" }), /no OpenRouter key/, "a missing key -> refused before curl");
  ok(!existsSync(CURL_ARGS), "missing key: curl not invoked");
  refused(keyRun({ BATTERY_RECONCILE_TEST_KEY: "sk-test-fake" }), /curl exit 7/, "curl failure -> refused");
  r = keyRun({ BATTERY_RECONCILE_TEST_KEY: "sk-test-fake", FAKE_CURL: "ok", FAKE_CURL_BODY: JSON.stringify({ data: { usage_daily: 0.3, byok_usage_daily: 0 } }) });
  const cargs = readFileSync(CURL_ARGS, "utf8").trim().split("\n").pop(), cin = readFileSync(CURL_STDIN, "utf8");
  ok(r.status === 0 && /^-q -sS --proto =https --proto-redir =https -m 30 https:\/\/openrouter\.ai\/api\/v1\/key --config -$/.test(cargs),
    `S6: curl argv is -q first, https-only, the key-info URL, --config - (${cargs})`);
  ok(!cargs.includes("sk-test-fake") && cin === 'header = "Authorization: Bearer sk-test-fake"\n' && !r.stdout.includes("sk-test-fake") && !r.stderr.includes("sk-test-fake"),
    "the key goes only on curl's stdin (never argv, never printed)");
} finally {
  rmSync(T, { recursive: true, force: true });
}
console.log(`test_spend_reconciliation: ${passes} pass, ${fails} fail`);
process.exit(fails ? 1 : 0);
