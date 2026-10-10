// experiments/battery/usage_watchdog_arm.mjs — launch_wave.mjs's side of the usage watchdog (G6 (b)): spawn it, wait for
// "armed", and report its exit. A module of its own so the arming path is tested directly (test_usage_watchdog.mjs);
// the launcher's live path cannot run in tests, because a test launch never passes the gates.
//
// armUsageWatchdog({ script, cwd, env, threshold, targetPid, heartbeat, poolPidFile, waitMs, onExit })
//   -> { child, heartbeat: <the armed heartbeat> } once the watchdog reports "armed";
//   -> { child: null, why } if it does not arm within waitMs (it is then stopped).
// onExit(code) is called whenever the watchdog exits after arming; the launcher decides what that means.
import { spawn } from "node:child_process";
import { readFileSync, rmSync } from "node:fs";

export async function armUsageWatchdog({ script, cwd, env, threshold, targetPid, heartbeat, poolPidFile, waitMs = 90000, onExit = () => {} }) {
  rmSync(heartbeat, { force: true });
  const args = [script, "--threshold", String(threshold), "--target-pid", String(targetPid), "--heartbeat", heartbeat,
    ...(poolPidFile ? ["--pool-pid-file", poolPidFile] : [])];
  const child = spawn(process.execPath, args, { cwd, env, stdio: "inherit" });
  let exited = null;
  child.on("exit", (code) => { exited = code; });
  let armed = null;
  for (let t = 0; t < waitMs && !armed && exited === null; t += 250) {
    await new Promise((r) => setTimeout(r, 250));
    let h = null; try { h = JSON.parse(readFileSync(heartbeat, "utf8")); } catch {}
    if (h && h.status === "armed") armed = h;
    else if (h && h.status === "failed") break;
  }
  if (!armed) {
    try { child.kill("SIGTERM"); } catch {}
    return { child: null, why: exited !== null ? `the watchdog exited (code ${exited}) before arming` : "the watchdog did not arm (no baseline usage)" };
  }
  child.on("exit", (code) => onExit(code));
  return { child, heartbeat: armed };
}
