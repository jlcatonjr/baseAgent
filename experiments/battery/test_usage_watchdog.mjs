// experiments/battery/test_usage_watchdog.mjs — the automated spend backstop (usage_watchdog.mjs) and launch_wave.mjs
// gate G6 (b) --usage-watchdog. ZERO SPEND: every watchdog runs under BATTERY_WATCHDOG_TEST_USAGE_FILE (no key read, no
// network), and a tripwire `curl` first on PATH fails the test if any child calls it.
// Usage: node experiments/battery/test_usage_watchdog.mjs        Exit 0 all pass, 1 any failure.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, writeFileSync, readFileSync, chmodSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { armUsageWatchdog } from "./usage_watchdog_arm.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const WD = resolve(HERE, "usage_watchdog.mjs"), LW = resolve(HERE, "launch_wave.mjs");
let fails = 0, passes = 0;
const ok = (c, msg) => { if (c) passes++; else { fails++; console.log("FAIL " + msg); } return !!c; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const T = mkdtempSync(join(tmpdir(), "ba-watchdog-test-"));
const MARK = join(T, "CURL_CALLED");
writeFileSync(join(T, "curl"), `#!/bin/sh\necho "$@" >> "${MARK}"\nexit 7\n`); chmodSync(join(T, "curl"), 0o755);
const USAGE = join(T, "usage.txt");
const baseEnv = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/openrouter|api[_-]?key/i.test(k)
  && k !== "BATTERY_STUB_BACKEND" && k !== "BATTERY_ALLOW_ENV_KEY"));
const env = (extra = {}) => ({ ...baseEnv, PATH: `${T}:${process.env.PATH}`, BATTERY_WATCHDOG_TEST_USAGE_FILE: USAGE,
  BATTERY_WATCHDOG_TEST_INTERVAL_MS: "100", ...extra });
const once = (extra) => spawnSync(process.execPath, [WD, "--once"], { cwd: ROOT, env: env(extra), encoding: "utf8" });

// a stand-in for the launcher: records a SIGINT and exits
function target() {
  const got = join(T, `sigint-${Math.random().toString(36).slice(2)}`);
  const p = spawn(process.execPath, ["-e", `process.on("SIGINT",()=>{require("fs").writeFileSync(${JSON.stringify(got)},"1");process.exit(0)});setInterval(()=>{},1000)`]);
  return { p, got };
}
function watch(pid, hb, extra = [], envx = {}) {
  const w = spawn(process.execPath, [WD, "--threshold", "50", "--target-pid", String(pid), "--heartbeat", hb, ...extra],
    { cwd: ROOT, env: env(envx), stdio: "ignore" });
  const done = new Promise((r) => w.on("exit", (code) => r(code)));
  return { w, done };
}
const hbRead = (hb) => { try { return JSON.parse(readFileSync(hb, "utf8")); } catch { return null; } };
async function until(pred, ms = 5000) { for (let t = 0; t < ms; t += 50) { if (pred()) return true; await sleep(50); } return false; }

try {
  // ---- --once ---------------------------------------------------------------------------------------------------------
  writeFileSync(USAGE, "456.93");
  let r = once();
  ok(r.status === 0 && /usage is readable \(\$456\.93/.test(r.stdout), "--once: a readable usage exits 0");
  writeFileSync(USAGE, "not a number");
  r = once();
  ok(r.status === 2 && /REFUSED/.test(r.stderr), "--once: an unreadable usage exits 2");

  // ---- arguments --------------------------------------------------------------------------------------------------------
  for (const [args, why] of [[["--threshold", "0", "--target-pid", "99999", "--heartbeat", join(T, "h")], "threshold 0"],
                             [["--threshold", "50", "--target-pid", "1", "--heartbeat", join(T, "h")], "pid 1"],
                             [["--threshold", "50", "--target-pid", "99999"], "no heartbeat"]]) {
    r = spawnSync(process.execPath, [WD, ...args], { cwd: ROOT, env: env(), encoding: "utf8" });
    ok(r.status === 2, `refuses bad arguments: ${why}`);
  }

  // ---- trips above the threshold: SIGINT to the target, exit 3 -------------------------------------------------------
  {
    writeFileSync(USAGE, "100");
    const t = target(), hb = join(T, "hb-trip.json");
    const { done } = watch(t.p.pid, hb);
    ok(await until(() => (hbRead(hb) || {}).status === "armed"), "arms: heartbeat status armed");
    ok((hbRead(hb) || {}).baseline_usd === 100, "arms: baseline is the first read");
    writeFileSync(USAGE, "149.99");                               // +49.99: under the threshold of 50
    await sleep(400);
    ok((hbRead(hb) || {}).status === "armed" && (hbRead(hb) || {}).delta_usd === 49.99, "no trip at or under the threshold");
    writeFileSync(USAGE, "150.02");                               // +50.02: over
    const code = await done;
    ok(code === 3, `trips: exit 3 (got ${code})`);
    ok(await until(() => existsSync(t.got)), "trips: the target received SIGINT");
    ok((hbRead(hb) || {}).status === "tripped", "trips: heartbeat status tripped");
    t.p.kill("SIGKILL");
  }

  // ---- fails closed after --max-failures unreadable polls -------------------------------------------------------------
  {
    writeFileSync(USAGE, "10");
    const t = target(), hb = join(T, "hb-fail.json");
    const { done } = watch(t.p.pid, hb, ["--max-failures", "3"]);
    ok(await until(() => (hbRead(hb) || {}).status === "armed"), "fail-closed: arms first");
    writeFileSync(USAGE, "garbage");
    const code = await done;
    ok(code === 3 && /failed usage reads/.test((hbRead(hb) || {}).detail || ""), "fail-closed: trips after 3 failed reads");
    ok(await until(() => existsSync(t.got)), "fail-closed: the target received SIGINT");
    t.p.kill("SIGKILL");
  }

  // ---- refuses to arm without a baseline ------------------------------------------------------------------------------
  {
    writeFileSync(USAGE, "");
    const t = target(), hb = join(T, "hb-nobase.json");
    const { done } = watch(t.p.pid, hb);
    ok(await done === 2 && (hbRead(hb) || {}).status === "failed", "no baseline: exits 2, heartbeat failed");
    t.p.kill("SIGKILL");
  }

  // ---- exits when the target is gone --------------------------------------------------------------------------------------
  {
    writeFileSync(USAGE, "10");
    const t = target(), hb = join(T, "hb-gone.json");
    const { done } = watch(t.p.pid, hb);
    ok(await until(() => (hbRead(hb) || {}).status === "armed"), "target gone: arms first");
    t.p.kill("SIGKILL");
    ok(await done === 0 && (hbRead(hb) || {}).status === "stopped", "target gone: exits 0, heartbeat stopped");
  }

  // ---- the launcher died while armed: the orphaned pool is stopped, loudly, exit 4 -----------------------------------------
  {
    writeFileSync(USAGE, "10");
    const t = target(), pool = target(), hb = join(T, "hb-orphan.json"), pp = join(T, "pool-pid");
    writeFileSync(pp, String(pool.p.pid));
    const w = spawn(process.execPath, [WD, "--threshold", "50", "--target-pid", String(t.p.pid), "--heartbeat", hb, "--pool-pid-file", pp],
      { cwd: ROOT, env: env(), stdio: ["ignore", "ignore", "pipe"] });
    let err = ""; w.stderr.on("data", (d) => { err += d; });
    const done = new Promise((r) => w.on("exit", (c) => r(c)));
    ok(await until(() => (hbRead(hb) || {}).status === "armed"), "launcher gone: arms first");
    t.p.kill("SIGKILL");                                          // the launcher dies without stopping the watchdog
    const code = await done;
    ok(code === 4, `launcher gone: exit 4 (got ${code})`);
    ok(existsSync(pool.got), "launcher gone: the pool received SIGINT");
    ok((hbRead(hb) || {}).status === "launcher-gone" && /ALERT/.test(err), "launcher gone: heartbeat launcher-gone and an ALERT on stderr");
    pool.p.kill("SIGKILL");
  }

  // ---- the arming helper the launcher uses ------------------------------------------------------------------------------------
  {
    writeFileSync(USAGE, "20");
    const t = target(), hb = join(T, "hb-arm.json");
    let exitCode = null;
    const a = await armUsageWatchdog({ script: WD, cwd: ROOT, env: env(), threshold: 50, targetPid: t.p.pid, heartbeat: hb,
      waitMs: 5000, onExit: (c) => { exitCode = c; } });
    ok(a.child && a.heartbeat.status === "armed" && a.heartbeat.baseline_usd === 20 && a.heartbeat.test_hook === true,
      "arm helper: returns the armed heartbeat (test_hook marked)");
    writeFileSync(USAGE, "71");                                   // +51: trips
    ok(await until(() => exitCode !== null), "arm helper: onExit is called when the watchdog exits");
    ok(exitCode === 3 && existsSync(t.got), "arm helper: the trip reaches onExit (3) and the target got SIGINT");
    t.p.kill("SIGKILL");
    writeFileSync(USAGE, "");
    const t2 = target();
    const b = await armUsageWatchdog({ script: WD, cwd: ROOT, env: env(), threshold: 50, targetPid: t2.p.pid, heartbeat: join(T, "hb-arm2.json"), waitMs: 5000 });
    ok(b.child === null && /before arming|did not arm/.test(b.why), `arm helper: no baseline -> not armed (${b.why})`);
    t2.p.kill("SIGKILL");
  }

  // ---- launch_wave G6 (b) ------------------------------------------------------------------------------------------------
  const ZI = resolve(HERE, "waves/lean-2026-10-zi-rerun.json");
  const gates = (extra, envx) => spawnSync(process.execPath, [LW, "--gates-only", "--manifest", ZI, ...extra],
    { cwd: ROOT, env: env({ BATTERY_WAVE_TEST_NO_SPAWN: "1", ...envx }), encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
  const g6 = (out) => (out.match(/^  G6 (PASS|FAIL|STUB) — .*$/m) || [""])[0];
  writeFileSync(USAGE, "456.93");
  r = gates(["--usage-watchdog"]);
  ok(/G6 PASS — automated backstop/.test(g6(r.stdout)), `G6: --usage-watchdog with a readable usage passes (${g6(r.stdout).slice(0, 90)})`);
  writeFileSync(USAGE, "x");
  r = gates(["--usage-watchdog"]);
  ok(/G6 FAIL — --usage-watchdog: the watchdog could not read/.test(g6(r.stdout)), "G6: --usage-watchdog with an unreadable usage fails");
  r = gates([]);
  ok(/G6 FAIL — a spend backstop is required/.test(g6(r.stdout)), "G6: neither backstop fails");
  r = gates(["--credit-limit-confirmed", "60"]);
  ok(/G6 PASS — operator attests/.test(g6(r.stdout)), "G6: the attestation still passes on its own");
  writeFileSync(USAGE, "456.93");
  r = gates(["--credit-limit-confirmed", "60", "--usage-watchdog"]);
  ok(/G6 PASS — operator attests .*; automated backstop/.test(g6(r.stdout)), "G6: both backstops given -> both checked");
  writeFileSync(USAGE, "x");
  r = gates(["--credit-limit-confirmed", "60", "--usage-watchdog"]);
  ok(/G6 FAIL — --usage-watchdog/.test(g6(r.stdout)), "G6: both given and the watchdog cannot read -> FAIL");

  // G4: a watchdog test hook in a live launch is refused (it would feed the backstop a fake usage). --live here is
  // refused by G1/G6 anyway and BATTERY_WAVE_TEST_NO_SPAWN=1 stops it before any pool.
  r = spawnSync(process.execPath, [LW, "--live", "--manifest", ZI, "--usage-watchdog"],
    { cwd: ROOT, env: env({ BATTERY_WAVE_TEST_NO_SPAWN: "1" }), encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
  ok(r.status === 2 && /G4/.test(r.stderr + r.stdout) && /BATTERY_WATCHDOG_TEST_USAGE_FILE/.test(r.stdout), "G4: watchdog test hooks are refused in a live launch");

  ok(!existsSync(MARK), "zero spend: no child ran curl");
} finally {
  rmSync(T, { recursive: true, force: true });
}
console.log(`test_usage_watchdog: ${passes} pass, ${fails} fail`);
process.exit(fails ? 1 : 0);
