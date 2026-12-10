// experiments/battery/usage_watchdog.mjs — an automated, provider-observed spend backstop for a paid battery wave: the
// alternative to an operator-attested provider-side credit limit in launch_wave.mjs gate G6 (Jim, 2026-10-10: "proceed
// along whichever path you can fully automate").
//
// Reader: the operator, and @security re-checking the backstop. launch_wave.mjs --usage-watchdog spawns this as a child
// before any pool runs. It reads the key's provider-reported total usage (GET /api/v1/key, data.usage) once as a
// baseline, then every --interval seconds; when usage - baseline exceeds --threshold (the wave cap), it sends SIGINT
// to --target-pid (the launcher, which forwards it to the running pool: the pool kills and charges its cells) and
// exits 3. The launcher's own cap stays the primary control; this catches what the launcher's accounting would miss,
// from the provider's figures, independently of it.
//   - Scope: the key's usage counts EVERY call on that key in the window, including other sessions'. It can only trip
//     early, never late.
//   - Fail closed: an unreadable usage --max-failures polls in a row (default 10, ~10 min) also trips. A lagging usage
//     counter delays a trip; the launcher's cap and paid_cell's per-cell caps bound the spend meanwhile.
//   - Heartbeat: --heartbeat <file> (JSON, rewritten every poll): status armed | tripped | stopped, baseline, last usage,
//     delta, threshold, polls, failures. The launcher waits for "armed" before any pool and stops the wave if this
//     process exits while the wave runs.
//   - --once: one read, print it, exit 0 (the --gates-only check that the key can be read; nothing is armed).
// Key handling as reconcile_spend.mjs: read from .env by openrouter_backend.mjs readOpenRouterKey() in THIS process
// (the launcher never reads it); passed to curl only via `--config -` on stdin, `-q` first, https only; never logged.
// When --target-pid is gone: a normal end of the wave stops this process first (SIGTERM from the launcher, status
// "stopped"), so a target that vanishes while armed means the launcher died (e.g. SIGKILL). Then, if --pool-pid-file
// names a live pool, the watchdog SIGINTs it (the pool kills and charges its cells), reports loudly on stderr and in the
// heartbeat (status "launcher-gone"), waits for the pool to exit and exits 4. With no live pool it exits 0 ("stopped").
// Test hooks (no key, no network): BATTERY_WATCHDOG_TEST_USAGE_FILE=<file> (each poll reads a number from it; a
// non-number is a failed poll), BATTERY_WATCHDOG_TEST_INTERVAL_MS=<ms> (overrides --interval).
// usage: node usage_watchdog.mjs --threshold <USD> --target-pid <pid> --heartbeat <file> [--pool-pid-file <file>]
//                                [--interval 60] [--max-failures 10]
//        node usage_watchdog.mjs --once
import { readFileSync, writeFileSync, renameSync } from "node:fs";
import { getKeyInfo } from "./key_info.mjs";

const argv = process.argv.slice(2);
const has = (k) => argv.includes("--" + k);
const flag = (k, d) => { const i = argv.indexOf("--" + k); return i > -1 ? argv[i + 1] : d; };
const say = (m) => { try { console.log(`usage_watchdog: ${m}`); } catch {} };
const die = (m) => { console.error(`usage_watchdog: REFUSED — ${m}`); process.exit(2); };
const TEST_USAGE = process.env.BATTERY_WATCHDOG_TEST_USAGE_FILE || null;

// One read of the key's total usage (USD), or null on any failure (never throws; never logs the key).
async function readUsage() {
  if (TEST_USAGE) {
    let t = ""; try { t = readFileSync(TEST_USAGE, "utf8").trim(); } catch { return null; }
    const x = Number(t); return t !== "" && Number.isFinite(x) && x >= 0 ? x : null;
  }
  const r = await getKeyInfo();
  if (!r.ok) return null;
  let d; try { d = JSON.parse(r.body); } catch { return null; }
  const x = d && !d.error && d.data ? d.data.usage : undefined;
  return typeof x === "number" && Number.isFinite(x) && x >= 0 ? x : null;
}

if (has("once")) {
  const u = await readUsage();
  if (u === null) die("could not read the key's usage (key, network or response)");
  say(`ok: the key's provider-reported usage is readable ($${u.toFixed(6)})`);
  process.exit(0);
}

const num = (k, d) => { const v = flag(k, d); const x = Number(v); if (v === undefined || v === null || !Number.isFinite(x)) die(`--${k} needs a number`); return x; };
const THRESHOLD = num("threshold"), TARGET = num("target-pid"), MAXF = num("max-failures", "10");
const INTERVAL_MS = process.env.BATTERY_WATCHDOG_TEST_INTERVAL_MS ? Number(process.env.BATTERY_WATCHDOG_TEST_INTERVAL_MS) : num("interval", "60") * 1000;
const HB = flag("heartbeat", null), POOL_PID_FILE = flag("pool-pid-file", null);
if (!(THRESHOLD > 0)) die("--threshold must be > 0");
if (!(Number.isInteger(TARGET) && TARGET > 1)) die("--target-pid must be a process id");
if (!(Number.isInteger(MAXF) && MAXF >= 1)) die("--max-failures must be an integer >= 1");
if (!(INTERVAL_MS >= 10)) die("--interval too small");
if (!HB) die("--heartbeat <file> is required");

const state = { schema: "baseagent-usage-watchdog/v1", pid: process.pid, target_pid: TARGET, threshold_usd: THRESHOLD,
  interval_s: INTERVAL_MS / 1000, max_failures: MAXF, status: "starting", baseline_usd: null, last_usd: null, delta_usd: null,
  polls: 0, failures: 0, started: new Date().toISOString(), last_poll: null, ...(TEST_USAGE ? { test_hook: true } : {}) };
const beat = () => { const tmp = HB + ".tmp"; writeFileSync(tmp, JSON.stringify(state) + "\n"); renameSync(tmp, HB); };
const alive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return !!(e && e.code === "EPERM"); } };

const base = await readUsage();
if (base === null) { state.status = "failed"; state.detail = "baseline usage unreadable"; beat(); die("could not read the baseline usage"); }
state.baseline_usd = base; state.last_usd = base; state.delta_usd = 0; state.status = "armed"; state.last_poll = new Date().toISOString();
beat();
say(`armed: baseline $${base.toFixed(6)}, threshold $${THRESHOLD}, every ${INTERVAL_MS / 1000} s, target pid ${TARGET}`);

const trip = (why) => {
  state.status = "tripped"; state.detail = why; beat();
  say(`TRIPPED — ${why}; sending SIGINT to ${TARGET}`);
  try { process.kill(TARGET, "SIGINT"); } catch {}
  process.exit(3);
};
for (const sig of ["SIGINT", "SIGTERM", "SIGHUP"]) process.on(sig, () => { state.status = "stopped"; state.detail = sig; beat(); process.exit(0); });

// The launcher is gone while armed: stop its orphaned pool (if any), loudly, then exit.
async function launcherGone() {
  let pool = null;
  try { const x = Number(readFileSync(POOL_PID_FILE, "utf8").trim()); if (Number.isInteger(x) && x > 1 && alive(x)) pool = x; } catch {}
  if (pool === null) { state.status = "stopped"; state.detail = "target gone (no live pool)"; beat(); process.exit(0); }
  state.status = "launcher-gone"; state.detail = `the launcher (pid ${TARGET}) died while armed; SIGINT sent to its pool (pid ${pool})`; beat();
  console.error(`usage_watchdog: ALERT — ${state.detail}`);
  try { process.kill(pool, "SIGINT"); } catch {}
  for (let i = 0; i < 1200 && alive(pool); i++) await new Promise((r) => setTimeout(r, 500));   // up to 10 min
  if (alive(pool)) { console.error(`usage_watchdog: ALERT — the pool (pid ${pool}) is still running after SIGINT; stop it by hand`);
    state.detail += "; the pool did not exit within 10 min"; beat(); }
  process.exit(4);
}

let busy = false;
setInterval(async () => {
  if (busy) return; busy = true;
  if (!alive(TARGET)) { await launcherGone(); return; }
  const u = await readUsage();
  state.polls++; state.last_poll = new Date().toISOString();
  if (u === null) {
    state.failures++; beat();
    if (state.failures >= MAXF) trip(`${state.failures} failed usage reads in a row (fail closed)`);
    busy = false; return;
  }
  state.failures = 0; state.last_usd = u; state.delta_usd = +(u - base).toFixed(6); beat();
  if (u - base > THRESHOLD) trip(`usage rose $${(u - base).toFixed(4)} since launch, above the threshold $${THRESHOLD}`);
  busy = false;
}, INTERVAL_MS);
