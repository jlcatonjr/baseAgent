// experiments/battery/reconcile_spend.mjs — replace a STOPPED wave's worst-case charges by a provider-observed UPPER
// BOUND (2026-10-04; tmp/by-week/2026-W40/wave-spend-reconciliation.plan.md; hygiene B1 + security S2-S6 fixes).
//
// Reader: the operator before resuming a wave; @security re-checking the cap accounting.
// Usage:  node experiments/battery/reconcile_spend.mjs --wave experiments/battery/waves/lean-2026-10.json [--apply]
// TWO READINGS. A dry run (no --apply) runs every check, makes the GET, prints the record it would write, and appends
// its READING (ts, usage_daily, byok_usage_daily, covered hashes) to <out_root>/spend-reconciliation.pending.jsonl.
// --apply requires such a pending reading at least SETTLE_S old, on the same UTC day, over the same covered bytes, and a
// fresh reading EQUAL to it (same usage_daily and byok_usage_daily); then it appends ONE record to
// <out_root>/spend-reconciliation.jsonl. Otherwise: "usage still settling; run dry again later". runs.jsonl and the
// fallback files are never edited. prior_spend.mjs (waveSpend) then counts observed_usd + every row AFTER the prefixes.
//
// The observation: OpenRouter GET /api/v1/key -> data.usage_daily, the key's usage (USD credits) since 00:00 UTC of the
// current day. It includes ALL usage of the key that day (other runs too), so it is an UPPER bound on the covered rows,
// never a measurement of them, and only for rows written on that UTC day after 00:00. BYOK spend is NOT in usage_daily
// (data.byok_usage_daily), so any BYOK usage that day is refused. (Field semantics: OpenRouter API reference, "Get
// current API key" — confirm against the live docs before relying on it; @reference-manager.)
//
// Same-UTC-day enforcement (rows carry NO timestamp, so it rests on file metadata): every live run manifest in out_root
// started (and finished, if recorded) on the query's UTC day; every covered file (runs.jsonl, fallback) was CREATED
// (birthtime; ctime where the filesystem reports no birthtime, said so in the output: a weaker bound) at or after 00:00
// UTC of that day and last written (mtime) on that day, at least SETTLE_S before the query. Not detectable: rows copied
// by hand into a file created that day.
// Further refusals (exit 2; every check up to the GET runs before any key read or network):
//   - a launcher/pool lock is present; this run itself holds <out_root>/.launch_wave.lock for its duration, so no
//     launcher can start meanwhile;
//   - a paid_cell / paid_schelling / launch_wave process, or a curl process whose command line names openrouter, is
//     running (pgrep -f; BEST-EFFORT: it sees this host's processes only, and refuses if pgrep cannot run);
//   - a covered prefix holds an unparseable line or ends in a partial row; there is no recorded spend to replace;
//   - after the GET: usage_daily not a finite number >= 0, below the covered rows' recorded ACTUAL cost, byok_usage_daily
//     > 0 (or present and not a number), the UTC day changed during the query, or a covered file changed during it.
// Network: exactly ONE curl GET; the key goes via `--config -` on stdin (never argv, never logged), `-q` first, https only
// (--proto =https --proto-redir =https), as openrouter_backend.mjs curlArgv/postJSON do for the chat calls.
// TEST HOOKS (offline tests only; honoured ONLY when out_root lies outside this repository, so they can never write for a
// real wave; any hook stamps test_hook: true, which launch_wave/paid_schelling's reader REJECTS):
//   BATTERY_RECONCILE_TEST_RESPONSE=<file>     the response body (no key read, no curl)
//   BATTERY_RECONCILE_TEST_KEY=<value>|__missing__   replaces the key read only (curl from PATH still runs)
//   BATTERY_RECONCILE_TEST_NOW=<ISO>[,<ISO>...] the clock, one value per reading (the last repeats)
//   BATTERY_RECONCILE_TEST_BIRTHTIME=<ISO>|unavailable   the covered files' birthtime
//   BATTERY_RECONCILE_TEST_APPEND_DURING=<text> appended to the first covered runs.jsonl during the GET
import { existsSync, readFileSync, readdirSync, statSync, appendFileSync, openSync, writeSync, closeSync, rmSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { hostname } from "node:os";
import { resolve, dirname, join, relative, isAbsolute } from "node:path";
import { fileURLToPath } from "node:url";
import { RECON_FILE, RECON_SCHEMA, filePrefix, fallbackPathOf, tallySpendText, loadReconciliation, sha256 } from "./prior_spend.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const KEY_INFO_URL = "https://openrouter.ai/api/v1/key";
const SOURCE = "openrouter /api/v1/key usage_daily";
const SETTLE_S = 600;
const PENDING_FILE = "spend-reconciliation.pending.jsonl", READING_SCHEMA = "baseagent-spend-reading/v1";
const PROC_RE = "paid_cell\\.mjs|paid_schelling\\.mjs|launch_wave\\.mjs|curl.*openrouter";
const argv = process.argv.slice(2);
const has = (k) => argv.includes("--" + k);
const flag = (k, d) => { const i = argv.indexOf("--" + k); return i > -1 ? argv[i + 1] : d; };
const refuse = (msg) => { console.error(`reconcile_spend: REFUSED — ${msg}`); process.exit(2); };
const say = (m) => { try { console.log(m); } catch {} };
const rel = (p) => relative(ROOT, p) || p;
const APPLY = has("apply");

// ---- the wave -----------------------------------------------------------------------------------------------------------
if (!has("wave") || !flag("wave")) refuse("--wave <manifest.json> is required");
const WAVE_PATH = resolve(ROOT, flag("wave"));
let M; try { M = JSON.parse(readFileSync(WAVE_PATH, "utf8")); } catch (e) { refuse(`cannot read ${WAVE_PATH}: ${e.message}`); }
if (!M || M.schema !== "baseagent-battery-wave/v1") refuse(`wave schema ${JSON.stringify(M && M.schema)} (want baseagent-battery-wave/v1)`);
if (!Array.isArray(M.parts) || typeof M.out_root !== "string") refuse("wave manifest lacks parts[] / out_root");
const OUT_ROOT = resolve(ROOT, M.out_root);
const POOL_OUTS = M.parts.flatMap((p) => p.blocks.map((b) => `${p.name}/${b}`));
const relRoot = relative(ROOT, OUT_ROOT), inRepo = !relRoot.startsWith("..") && !isAbsolute(relRoot);
const H = { resp: "BATTERY_RECONCILE_TEST_RESPONSE", key: "BATTERY_RECONCILE_TEST_KEY", now: "BATTERY_RECONCILE_TEST_NOW",
            birth: "BATTERY_RECONCILE_TEST_BIRTHTIME", during: "BATTERY_RECONCILE_TEST_APPEND_DURING" };
const hook = (k) => process.env[H[k]] ?? null;
const HOOKS = Object.keys(H).some((k) => hook(k) !== null);
if (HOOKS && inRepo) refuse("a BATTERY_RECONCILE_TEST_* hook is set but out_root is inside the repository; the hooks are for offline tests only");
const CLOCK = hook("now") !== null ? hook("now").split(",") : null;
let clockI = 0;
const now = () => CLOCK ? new Date(CLOCK[Math.min(clockI++, CLOCK.length - 1)]) : new Date();
const NOW0 = now();
if (Number.isNaN(NOW0.getTime())) refuse(`${H.now} is not a time`);
const utcDay = (d) => d.toISOString().slice(0, 10);
const DAY = utcDay(NOW0), DAY_START = Date.parse(`${DAY}T00:00:00.000Z`);
if (!existsSync(OUT_ROOT)) refuse(`out_root ${OUT_ROOT} does not exist`);

// ---- locks: refuse any, then hold the launcher lock for this run ---------------------------------------------------------
const WAVE_LOCK = join(OUT_ROOT, ".launch_wave.lock");
const locks = [WAVE_LOCK, ...POOL_OUTS.map((o) => join(OUT_ROOT, o, ".paid_schelling.lock"))].filter(existsSync);
if (locks.length) refuse(`lock(s) present: ${locks.map(rel).join(", ")}. The wave must be stopped (a stale lock is removed by hand, after checking no launcher/pool runs).`);
const LOCK_TEXT = JSON.stringify({ pid: process.pid, host: hostname(), started: new Date().toISOString(), mode: "reconcile_spend", wave_id: M.wave_id }) + "\n";
let LOCK_HELD = false;
try { const fd = openSync(WAVE_LOCK, "wx"); writeSync(fd, LOCK_TEXT); closeSync(fd); LOCK_HELD = true; }
catch (e) { refuse(e && e.code === "EEXIST" ? `lock(s) present: ${rel(WAVE_LOCK)} (taken meanwhile)` : `cannot create ${WAVE_LOCK}: ${e && e.message}`); }
process.on("exit", () => { if (!LOCK_HELD) return; LOCK_HELD = false; try { if (readFileSync(WAVE_LOCK, "utf8") === LOCK_TEXT) rmSync(WAVE_LOCK, { force: true }); } catch {} });
for (const sig of ["SIGINT", "SIGTERM", "SIGHUP"]) process.on(sig, () => process.exit(130));

// ---- running battery / provider processes (best-effort, this host only) ------------------------------------------------
{ const p = spawnSync("pgrep", ["-f", PROC_RE], { encoding: "utf8" });
  if (p.error || (p.status !== 0 && p.status !== 1)) refuse(`cannot check running processes (pgrep: ${p.error ? p.error.message : `exit ${p.status}`}); refusing (fail-safe)`);
  const pids = p.status === 0 ? p.stdout.split(/\s+/).filter((x) => x && +x !== process.pid && +x !== process.ppid) : [];
  if (pids.length) {
    const ps = spawnSync("ps", ["-o", "pid=,command=", "-p", pids.join(",")], { encoding: "utf8" });
    refuse(`battery/provider process(es) running (pgrep -f '${PROC_RE}'): ${pids.join(", ")}${ps.status === 0 && ps.stdout.trim() ? `\n${ps.stdout.trim().slice(0, 600)}` : ""}`
      + "\nStop them (or wait) before reconciling.");
  } }

// ---- run manifests ----------------------------------------------------------------------------------------------------
const manifests = readdirSync(OUT_ROOT).filter((f) => /^run-manifest-.*\.json$/.test(f)).map((f) => {
  try { return { f, m: JSON.parse(readFileSync(join(OUT_ROOT, f), "utf8")) }; } catch { refuse(`run manifest ${f} does not parse`); } });
const live = manifests.filter((x) => x.m && x.m.mode === "live");
if (!live.length) refuse(`no live run manifest in ${OUT_ROOT}: the launch time cannot be bounded`);
for (const { f, m } of live) for (const k of ["started", "finished"]) {
  if (k === "finished" && m[k] == null) continue;
  const t = new Date(m[k]);
  if (Number.isNaN(t.getTime())) refuse(`${f}: ${k} is not a time`);
  if (utcDay(t) !== DAY) refuse(`${f}: ${k} ${m[k]} is on UTC day ${utcDay(t)}, the query is on ${DAY}: usage_daily (since 00:00 UTC ${DAY}) cannot bound rows written before that`);
}

// ---- the covered prefixes ----------------------------------------------------------------------------------------------
function snapshot() {
  const covers = {}, files = [];
  let replaced = 0, actual = 0, rows = 0;
  for (const out of POOL_OUTS) {
    const dir = join(OUT_ROOT, out), rp = join(dir, "runs.jsonl"), fp = fallbackPathOf(dir);
    const r = filePrefix(rp), fb = filePrefix(fp);
    if (!r.bytes && !fb.bytes && !r.trailing && !fb.trailing) continue;
    for (const [p, x] of [[rp, r], [fp, fb]]) {
      if (x.trailing) refuse(`${rel(p)} ends with ${x.trailing} byte(s) of a partial row: the wave is not quiescent`);
      if (!x.bytes) continue;
      const t = tallySpendText(x.text);
      if (t.unparsed) refuse(`${rel(p)} holds ${t.unparsed} unparseable line(s): their spend is unknown`);
      replaced += t.actual + t.charged; actual += t.actual; rows += t.liveRows;
      files.push(p);
    }
    covers[out] = { runs_lines: r.lines, runs_bytes: r.bytes, runs_sha256: r.sha256,
                    fallback_lines: fb.lines, fallback_bytes: fb.bytes, fallback_sha256: fb.sha256 };
  }
  return { covers, files, replaced, actual, rows, hash: sha256(JSON.stringify(covers)) };
}
const S = snapshot();
if (!Object.keys(S.covers).length || !(S.replaced > 0)) refuse("no recorded spend to replace in the wave's pools");
for (const p of S.files) {
  const st = statSync(p);
  if (utcDay(st.mtime) !== DAY) refuse(`${rel(p)} was last written ${st.mtime.toISOString()} (UTC day ${utcDay(st.mtime)}), not on the query's UTC day ${DAY}`);
  if (NOW0 - st.mtime < SETTLE_S * 1000) refuse(`${rel(p)} was written ${Math.round((NOW0 - st.mtime) / 1000)} s ago; wait ${SETTLE_S} s after the last write (provider usage may lag)`);
  // B1: creation time. birthtime where the filesystem has one; else ctime (a change time >= creation: weaker, said so).
  let created = st.birthtimeMs > 0 ? st.birthtime : null, basis = "birthtime";
  if (hook("birth") !== null) created = hook("birth") === "unavailable" ? null : new Date(hook("birth"));
  if (!created || Number.isNaN(created.getTime())) {
    created = st.ctime; basis = "ctime";
    say(`  NOTE: no birthtime for ${rel(p)}; using ctime ${created.toISOString()} (a change time, not a creation time: a weaker bound)`);
  }
  if (created.getTime() < DAY_START) refuse(`${rel(p)} was created (${basis}) ${created.toISOString()}, before 00:00 UTC ${DAY}: it may hold rows written before the query day, which usage_daily does not bound`);
}
const prev = loadReconciliation(OUT_ROOT, POOL_OUTS);
say(`reconcile_spend: wave ${M.wave_id}, out_root ${rel(OUT_ROOT)}, query UTC day ${DAY}${APPLY ? " (--apply)" : " (dry reading)"}`);
say(`  covered: ${Object.entries(S.covers).map(([o, c]) => `${o} runs ${c.runs_lines} + fallback ${c.fallback_lines} line(s)`).join("; ")}`);
say(`  recorded for the covered rows: actual $${S.actual.toFixed(6)}, actual + charged upper bounds + unsettled $${S.replaced.toFixed(6)} (${S.rows} live row(s))`);
say(`  live run manifest(s): ${live.map((x) => `${x.f} (started ${x.m.started})`).join(", ")}`);
say(`  existing reconciliation: ${prev.status}${prev.status === "none" ? "" : ` (${prev.why})`}`);

// ---- S3: --apply needs a settled earlier dry reading (chosen BEFORE the GET) -------------------------------------------
const PENDING = join(OUT_ROOT, PENDING_FILE);
const SETTLING = "usage still settling; run dry again later";
let earlier = null;
if (APPLY) {
  const rs = existsSync(PENDING) ? readFileSync(PENDING, "utf8").split("\n").filter((l) => l.trim()).map((l) => { try { return JSON.parse(l); } catch { return null; } }) : [];
  const ok = rs.filter((x) => x && x.schema === READING_SCHEMA && x.utc_day === DAY && x.covers_sha256 === S.hash && !!x.test_hook === HOOKS
    && Number.isFinite(Date.parse(x.ts)) && NOW0 - Date.parse(x.ts) >= SETTLE_S * 1000);
  earlier = ok.length ? ok[ok.length - 1] : null;
  if (!earlier) refuse(`${SETTLING} (--apply needs a dry reading in ${rel(PENDING)} at least ${SETTLE_S} s old, on UTC day ${DAY}, over the same covered bytes)`);
  say(`  earlier dry reading: ${earlier.ts} usage_daily $${earlier.usage_daily} byok_usage_daily ${JSON.stringify(earlier.byok_usage_daily)}`);
}

// ---- the single GET ----------------------------------------------------------------------------------------------------
// The backend module is imported only on the live path (importing it reads nothing; the key is read on the call below).
const backend = hook("resp") !== null || hook("key") !== null ? null : await import("./openrouter_backend.mjs");
function fetchKeyInfo() {
  if (hook("resp") !== null) { say(`  TEST HOOK: response from ${hook("resp")} (no key read, no network)`); return readFileSync(hook("resp"), "utf8"); }
  let key;
  try {
    if (hook("key") !== null) { if (hook("key") === "__missing__") throw new Error("no OpenRouter key (test hook)"); key = hook("key"); }
    else key = backend.readOpenRouterKey();
  } catch (e) { refuse(String((e && e.message) || e)); }
  // Same discipline as openrouter_backend.mjs curlArgv()/postJSON(): `-q` first (no ~/.curlrc), the key only in a
  // `--config -` header on stdin (never argv), plus https-only for this GET (S6).
  const r = spawnSync("curl", ["-q", "-sS", "--proto", "=https", "--proto-redir", "=https", "-m", "30", KEY_INFO_URL, "--config", "-"],
    { input: `header = "Authorization: Bearer ${key}"\n`, encoding: "utf8", maxBuffer: 1024 * 1024 });
  key = null;
  if (r.error || r.status !== 0) refuse(`curl ${r.error ? r.error.message : `exit ${r.status}`}: ${(r.stderr || "").slice(0, 120)}`);
  return r.stdout;
}
const body = fetchKeyInfo();
if (hook("during") !== null && S.files.length) appendFileSync(S.files[0], hook("during"));
const NOW1 = now();
let d; try { d = JSON.parse(body); } catch { refuse(`the key-info response is not JSON: ${String(body).slice(0, 80)}`); }
if (d && d.error) refuse(`the key-info response is an error: ${JSON.stringify(d.error).slice(0, 120)}`);
const X = d && d.data ? d.data.usage_daily : undefined;
const BYOK = d && d.data ? d.data.byok_usage_daily : undefined;
if (!(typeof X === "number" && Number.isFinite(X) && X >= 0)) refuse(`data.usage_daily is ${JSON.stringify(X)}, not a finite number >= 0`);
say(`  observed: usage_daily $${X.toFixed(6)}; byok_usage_daily ${BYOK === undefined ? "absent" : JSON.stringify(BYOK)}`);
if (BYOK !== undefined && !(typeof BYOK === "number" && Number.isFinite(BYOK))) refuse(`data.byok_usage_daily is ${JSON.stringify(BYOK)}, not a number`);
if (BYOK > 0) refuse(`byok_usage_daily $${BYOK} > 0: BYOK spend is not in usage_daily, so usage_daily cannot bound the day's calls`);
if (utcDay(NOW1) !== DAY) refuse(`the UTC day changed during the query (${DAY} -> ${utcDay(NOW1)}); run again`);
if (X + 1e-12 < S.actual) refuse(`usage_daily $${X} is below the covered rows' recorded actual cost $${S.actual.toFixed(6)}: the observation cannot bound them (wrong key, or a lagging counter)`);
const S2 = snapshot();
if (S2.hash !== S.hash) refuse("a covered file changed during the query; the wave is not stopped");

// The reading (both modes): what the next --apply compares against.
appendFileSync(PENDING, JSON.stringify({ schema: READING_SCHEMA, ts: NOW1.toISOString(), utc_day: DAY, usage_daily: X,
  byok_usage_daily: BYOK ?? null, covers_sha256: S.hash, covers: S.covers, ...(HOOKS ? { test_hook: true } : {}) }) + "\n");
const record = { schema: RECON_SCHEMA, ts: NOW1.toISOString(), wave_id: M.wave_id, source: SOURCE, observed_usd: X, utc_day: DAY,
  scope_note: "includes ALL key usage this UTC day (upper bound)", byok_usage_daily: BYOK ?? null, covers: S.covers,
  replaced_usd: +S.replaced.toFixed(8), covered_actual_usd: +S.actual.toFixed(8), run_manifests: live.map((x) => x.f),
  ...(earlier ? { earlier_reading_ts: earlier.ts } : {}), ...(HOOKS ? { test_hook: true } : {}) };
say(`  usage_daily $${X.toFixed(6)} >= covered actual $${S.actual.toFixed(6)}: OK`);
say(`  effect: the covered rows count $${X.toFixed(4)} instead of $${S.replaced.toFixed(4)} (${X <= S.replaced ? "lower by" : "HIGHER by"} $${Math.abs(S.replaced - X).toFixed(4)})`);
if (!APPLY) {
  say(`DRY: reading recorded in ${rel(PENDING)}; run --apply after ${SETTLE_S} s (it needs an equal fresh reading). Would append to ${rel(join(OUT_ROOT, RECON_FILE))}:`);
  say(JSON.stringify(record)); process.exit(0);
}
if (X !== earlier.usage_daily || (BYOK ?? null) !== (earlier.byok_usage_daily ?? null))
  refuse(`${SETTLING} (fresh usage_daily $${X} != the ${earlier.ts} reading $${earlier.usage_daily}; this reading was recorded)`);
appendFileSync(join(OUT_ROOT, RECON_FILE), JSON.stringify(record) + "\n");
const chk = loadReconciliation(OUT_ROOT, POOL_OUTS, { acceptTestHook: HOOKS });
if (chk.status !== "valid") refuse(`appended, but the reader does not accept it (${chk.why}); it will be ignored (fail-safe)`);
say(`APPLIED: appended one record to ${rel(join(OUT_ROOT, RECON_FILE))}; the reader accepts it`
  + (HOOKS ? " (TEST record: launch_wave/paid_schelling reject test_hook records)" : ""));
