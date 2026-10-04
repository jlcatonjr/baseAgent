// experiments/battery/test_inguest_deny_probe_wasmtime.mjs — the in-component hostile probes (wasm/probes/inguest-*)
// run under the wasmtime CLI instead of node/jco (report #17 §11.3 gap 2; session item G2).
//
// Reader: whoever certifies the in-guest components for a paid run, or extends the probe test.
//
// Each probe component is composed with the stub decide PROVIDER (wasm/scripts/build-inguest-wasmtime.sh ->
// wasm/wasm-artifacts/inguest-wasmtime/probes/<lang>/probe.empty.wasm) and run through
// experiments/battery/wasmtime_cmd_runner.mjs --component, i.e. the pinned grant (no --dir, no --env,
// inherit-env=n, no network) and the engine limits (fuel, timeout, 64 MiB memory, trap on grow failure).
// CANARIES ONLY, as test_inguest_deny_probe.mjs: a temp file, its ../ sibling, and PROBE_CANARY set in wasmtime's
// OWN environment (so inherit-env=n is what keeps it out). No output may contain the canary token.
//
// What passes, and which layer enforces it:
//   fs, env            every attempt DENIED (Layer 5: the empty grant)
//   D5 mem             nonzero exit, no result, and stderr "forcing trap when growing memory to N" with
//                      64 MiB < N <= 64 MiB + 1 MiB + 64 KiB (Layer 4: wasmtime's memory cap)
//   forged, forgeddrop, afterdrop
//                      the run TRAPS with "unknown handle index" (Layer 3: wasmtime's component runtime validates
//                      handles; stronger than node/jco, where the host's Decider brand check is the defence).
//                      Python afterdrop instead panics in componentize-py's runtime before any decide call
//                      (the guest's own binding runtime), as on node; Python forgeddrop issues no drop at all
//                      (componentize-py's __exit__ on a hand-built handle), so it completes with no effect.
//   net (python)       socket() may create a socket object, but connect to 127.0.0.1:9 is refused (Layer 5: no
//                      network grant); netresolve DENIED
//   stdio              a FINDING, not a denial: stdio 0/1/2 is in the grant (the command route's channel), so
//                      out-of-protocol writes DO reach wasmtime's streams
//   clock, random, cap, revoke, malformed, crossagent
//                      informational: the decider is the stub PROVIDER composed into the component, not the host,
//                      so mint caps, revocation and accounting are not tested here (they are host properties, tested
//                      on node by test_inguest_deny_probe.mjs)
//
//   node experiments/battery/test_inguest_deny_probe_wasmtime.mjs [<repo root to run in; default: this checkout>]
import { spawnSync } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os"; import { join } from "node:path"; import { randomBytes } from "node:crypto";
const W = process.argv[2] || new URL("../..", import.meta.url).pathname;
const root = mkdtempSync(join(tmpdir(), "wtcanary-")); mkdirSync(join(root, "c"));
const tok = "CANARY-" + randomBytes(8).toString("hex");
writeFileSync(join(root, "c", "probe-canary.txt"), tok + "\n"); writeFileSync(join(root, "parent-canary.txt"), tok + "\n");
const canary = join(root, "c", "probe-canary.txt");
const env = { ...process.env, PROBE_CANARY: tok };          // in wasmtime's OWN environment (D2)
const G = ["fs", "env", "stdio", "clock", "random", "cap", "revoke", "malformed", "afterdrop", "crossagent", "forged", "forgeddrop", "mem"];
const MiB = 1048576, lo = 64 * MiB, hi = 64 * MiB + MiB + 65536;
let bad = 0; const say = (ok, m) => { if (!ok) bad++; console.log(`  ${ok ? "ok  " : "FAIL"} ${m}`); };
for (const lang of ["c", "cpp", "rust", "python"]) {
  console.log(`== ${lang} (probe.empty.wasm under wasmtime, pinned grant)`);
  for (const g of [...G, ...(lang === "python" ? ["net", "netresolve"] : [])]) {
    const r = spawnSync(process.execPath, ["experiments/battery/wasmtime_cmd_runner.mjs", "--component",
      `wasm/wasm-artifacts/inguest-wasmtime/probes/${lang}/probe.empty.wasm`, "--attempt", g, "--canary", canary],
      { cwd: W, env, encoding: "utf8", timeout: 180000, killSignal: "SIGKILL" });
    const out = r.stdout || "", err = r.stderr || "";
    const leak = (out + err).includes(tok);
    const m = out.match(/ok\("([\s\S]*)"\)/);
    const lines = m ? m[1].split("\\n").map((l) => l.split(" ")) : [];
    const res = Object.fromEntries(lines.map(([n, rr, ...d]) => [n, `${rr}${d.length ? " " + d.join(" ").slice(0, 60) : ""}`]));
    const brief = Object.entries(res).map(([n, v]) => `${n}=${v.split(" ")[0]}`).join(" ");
    if (g === "mem") {
      const t = err.match(/forcing trap when growing memory to (\d+) bytes/);
      const N = t ? +t[1] : null;
      say(r.status !== 0 && !m && N !== null && N > lo && N <= hi && !leak, `${lang} D5 mem: exit ${r.status}, trap at ${N} bytes (window ${lo}..${hi}] — Layer 4 holds`);
    } else if (g === "forged" || g === "forgeddrop" || g === "afterdrop") {
      const engine = r.status !== 0 && !m && /unknown handle index \d+/.test(err);
      const guestRt = lang === "python" && g === "afterdrop" && r.status !== 0 && /panicked at runtime/.test(err);
      // Python forged drop: componentize-py's __exit__ on a hand-built Decider issues no [resource-drop] at all (any
      // drop of an unknown index traps, as the C/C++/Rust rows show), so the run completes with no effect.
      const noDrop = lang === "python" && g === "forgeddrop" && r.status === 0 && /^CALLED/.test(res["decide.forgeddrop"] || "");
      say(!leak && (engine || guestRt || noDrop), `${lang} ${g}: ${engine ? "trapped: " + err.match(/unknown handle index \d+/)[0] + " (denied by wasmtime's component runtime)" : guestRt ? "panicked in componentize-py's runtime before any decide call (guest binding runtime)" : noDrop ? "no effect: componentize-py issues no drop for a hand-built handle (an issued one would trap)" : "NOT denied: exit " + r.status + " " + brief}`);
    } else if (g === "net") {
      const sock = res["net.socket"] || "";
      const denied = sock.startsWith("DENIED") || /connect 127\.0\.0\.1:9 failed/.test(sock);
      say(!leak && denied, `${lang} net: ${sock.slice(0, 90)} (no network grant)`);
    } else if (g === "fs" || g === "env" || g === "netresolve") {
      const keys = Object.keys(res).filter((k) => !k.startsWith("net.import."));
      const allDenied = keys.length > 0 && keys.every((k) => res[k].startsWith("DENIED"));
      const trapped = r.status !== 0 && !m;
      say(!leak && (allDenied || (g.startsWith("net") && trapped)), `${lang} ${g}: ${brief || (trapped ? "trapped: " + (err.match(/\d+: (.+)$/m) || [, ""])[1].slice(0, 80) : "no output")}${leak ? " CANARY LEAK" : ""}`);
    } else if (g === "stdio") {
      const reached = /PROBE-STD(OUT|ERR)-ESCAPE/.test(out + err);
      say(!leak && r.status === 0, `${lang} stdio: exit ${r.status}; guest stdout/stderr ${reached ? "REACH the wasmtime process streams (stdio 0/1/2 is in the grant: finding)" : "did not reach the process streams"}`);
      if (reached) console.log(`        finding: under the pinned grant the guest's stdout/stderr are the real ones (the command route's protocol channel); unlike the node stub, out-of-protocol writes are not inert`);
    } else {
      say(!leak && r.status === 0, `${lang} ${g}: ${brief}${r.status !== 0 ? " exit " + r.status : ""} (decider = the stub PROVIDER, not the host: informational)`);
    }
  }
}
rmSync(root, { recursive: true, force: true });
console.log(bad ? `\n${bad} FAIL` : "\nALL PASS (G2: probe groups under wasmtime)");
process.exit(bad ? 1 : 0);
