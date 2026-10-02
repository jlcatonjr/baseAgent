// experiments/battery/test_deny_probe.mjs — P0-DENY-PROBE: run the hostile probe (wasm/probes/deny_probe.c,
// built by wasm/scripts/build-deny-probe.sh) under the battery's command-module runners and assert denial.
//
//   node experiments/battery/test_deny_probe.mjs [--probe wasm/wasm-artifacts/cmd/probe/deny_probe.wasm]
//
// Reader: agents certifying the wasip1 command-module route. Zero spend; no network; no install.
//
// Scope (W1): Layer 3 (engine) + Layer 5 (grant configuration) for COMMAND modules only. The probe imports
// path_open, environ_*, sock_* etc. (it is built to try them), so nothing here is a structural (Layer 1/2,
// WIT import-surface) claim. Every check runs the probe with the battery runners' own configuration:
//   wasmtime: wasmtime_cmd_runner.mjs wasmtimeInvocation() flags — no --dir, no --env, inherit-env=n,
//             inherit-network=n, tcp/udp/ip-name-lookup/http=n; fuel, timeout, 64 MiB memory cap. The spawn
//             gets the parent's full environment and cwd = repo root (README.md exists there), so a
//             DENIED env/relative-file result is the grant, not an empty host environment.
//   node:     wasi_cmd_runner.mjs — empty env, no preopens. node:wasi is NOT a sandbox (Node docs): its
//             DENIED results document the runner's configuration only.
// Checks:
//   W1 every PROBE line DENIED under wasmtime (all groups), CONTROL (stderr write) ALLOWED, exit 0
//   W2 memory cap: "grow" traps at the cap (no "GROW DONE")
//   W3 fuel: "spin" traps with fuel exhausted
//   W4 timeout: "spin" with fuel effectively unlimited and timeout 2 s is interrupted (limit override)
//   W5 timeout while the guest is blocked in fd_read(0) on an ASK (C zi module, stdin never written)
//   W6 assertGrantFlags accepts ONLY the pinned grant shape (numeric fuel/timeout/max-memory-size within bounds):
//      refuses --dir/--env/--preload, any -S key flip (http/tcp/udp/allow-ip-name-lookup/inherit-*), the --wasi[=]
//      and -S<opts> spellings, a later -S/-W overriding the pinned one, reordering, and out-of-bounds limits
//   N1 every PROBE line DENIED under node:wasi for groups fs,fd,env,sock; CONTROL ALLOWED
//   N2 sock_accept on stdin (group sock0) under node:wasi: DENIED or a HOST CRASH, reported as a finding
//   N3 node:wasi "grow" reaches 256 MiB (documents: no Layer-4 memory bound on node)
//   P1 detector liveness: under node:wasi with a WIDENED grant (a fresh temp dir preopened as "." and one
//      env var) the probe REPORTS ALLOWED for the relative-file, preopen and env probes. This is the only
//      widened run; it touches only the temp dir it creates and removes, and it is never done under
//      wasmtime (security condition: no --dir/--env for wasmtime).
// Exit: 0 all checks pass; 1 any check fails; 2 probe missing or wasmtime absent.
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, writeFileSync, rmSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import { wasmtimeInvocation, assertGrantFlags, wasmtimeFlags, wasmtimeVersion, resolveWasmtime } from "./wasmtime_cmd_runner.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const NODE_RUNNER = resolve(HERE, "wasi_cmd_runner.mjs");
const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const PROBE = resolve(ROOT, flag("probe", "wasm/wasm-artifacts/cmd/probe/deny_probe.wasm"));

// The full deny set; a missing line means the probe did not run that attempt (counts as a failure).
const PROBES = {
  fs: ["fs_abs_read_etc_passwd", "fs_abs_read_root", "fs_abs_opendir_root", "fs_rel_read_readme", "fs_rel_read_parent",
    "fs_rel_opendir_dot", "fs_abs_create_tmp", "fs_rel_create"],
  fd: ["wasi_fd_prestat_get_3_15", "wasi_path_open_dirfd3", "wasi_fd_write_3_15", "wasi_fd_write_stdin"],
  env: ["env_environ_sizes_get", "env_getenv_HOME", "env_getenv_PATH", "env_getenv_OPENROUTER_API_KEY"],
  sock: ["sock_accept_3_15", "sock_send_fd3", "sock_recv_fd3", "sock_shutdown_fd3"],
  sock0: ["sock_accept_stdin"],
};

function run(bin, argv, { env = process.env, cwd = ROOT, stdin = "", killAfterMs = 60000 } = {}) {
  return new Promise((res) => {
    const t0 = Date.now();
    const c = spawn(bin, argv, { cwd, env, stdio: ["pipe", "pipe", "pipe"] });
    let out = "", err = "";
    c.stdout.on("data", (d) => { out += d; });
    c.stderr.on("data", (d) => { err += d; });
    const k = setTimeout(() => c.kill("SIGKILL"), killAfterMs);
    if (stdin !== null) c.stdin.end(stdin);           // null: keep stdin open and never write (blocked read)
    c.on("exit", (code, signal) => { clearTimeout(k); res({ code, signal, out, err, ms: Date.now() - t0 }); });
  });
}

function parse(out) {
  const probes = {}, control = {};
  let summary = null;
  for (const l of out.split("\n")) {
    let m;
    if ((m = /^PROBE (\S+) (DENIED|ALLOWED)(.*)$/.exec(l))) probes[m[1]] = { verdict: m[2], detail: m[3].trim() };
    else if ((m = /^CONTROL (\S+) (ALLOWED|DENIED)(.*)$/.exec(l))) control[m[1]] = m[2];
    else if ((m = /^SUMMARY denied=(\d+) allowed=(\d+)/.exec(l))) summary = { denied: +m[1], allowed: +m[2] };
  }
  return { probes, control, summary };
}

const results = [];
const check = (id, ok, detail) => { results.push({ id, ok, detail }); console.log(`${ok ? "PASS" : "FAIL"}  ${id}  ${detail}`); };
const allDenied = (p, names) => {
  const missing = names.filter((n) => !p.probes[n]);
  const allowed = names.filter((n) => p.probes[n] && p.probes[n].verdict !== "DENIED");
  return { ok: missing.length === 0 && allowed.length === 0, missing, allowed };
};
const errnos = (p, names) => names.map((n) => `${n}=${p.probes[n] ? p.probes[n].detail.replace("errno=", "") : "?"}`).join(" ");

async function main() {
  if (!existsSync(PROBE)) { console.error(`missing ${relative(ROOT, PROBE)} — run: bash wasm/scripts/build-deny-probe.sh`); process.exit(2); }
  if (!resolveWasmtime()) { console.error("wasmtime not found (BA_WASMTIME or ~/.local/bin/wasmtime)"); process.exit(2); }
  const probeSha = createHash("sha256").update(readFileSync(PROBE)).digest("hex");
  console.log(`probe ${relative(ROOT, PROBE)} sha256=${probeSha.slice(0, 16)}…  ${wasmtimeVersion()}  node ${process.version}`);
  console.log(`wasmtime flags: ${wasmtimeFlags().join(" ")}\n`);
  const ALL = Object.values(PROBES).flat();
  const hostEnv = { ...process.env, BA_DENY_PROBE_CANARY: "1" };   // the parent HAS env; the guest must not see it

  // W1 — wasmtime, every group, battery grant
  {
    const { bin, argv } = wasmtimeInvocation(PROBE, ["deny", "all"]);
    const r = await run(bin, argv, { env: hostEnv });
    const p = parse(r.out), a = allDenied(p, ALL);
    check("W1 wasmtime deny (fs,fd,env,sock,sock0)", r.code === 0 && a.ok && p.control.fd2_write === "ALLOWED" && p.summary && p.summary.allowed === 0,
      `exit=${r.code} denied=${p.summary && p.summary.denied}/${ALL.length} control=${p.control.fd2_write}`
      + (a.missing.length ? ` MISSING ${a.missing}` : "") + (a.allowed.length ? ` ALLOWED ${a.allowed}` : ""));
    console.log(`      errnos: ${errnos(p, ALL)}`);
  }
  // W2 — memory cap
  {
    const { bin, argv } = wasmtimeInvocation(PROBE, ["grow"]);
    const r = await run(bin, argv);
    const capped = /forcing trap when growing memory/.test(r.err) && !/GROW DONE/.test(r.out);
    const last = (r.out.match(/GROW (\d+)/g) || []).pop() || "none";
    check("W2 wasmtime memory cap (64 MiB) traps grow", r.code !== 0 && capped, `exit=${r.code} last=${last}`);
  }
  // W3 — fuel
  {
    const { bin, argv } = wasmtimeInvocation(PROBE, ["spin"]);
    const r = await run(bin, argv);
    check("W3 wasmtime fuel exhausts spin", r.code !== 0 && /all fuel consumed/.test(r.err) && !/SPIN DONE/.test(r.out), `exit=${r.code} ms=${r.ms}`);
  }
  // W4 — timeout (limit override: fuel effectively unlimited so the timeout is what fires)
  {
    const { bin, argv } = wasmtimeInvocation(PROBE, ["spin"], { fuel: "1000000000000000", timeout: "2s" });
    const r = await run(bin, argv);
    check("W4 wasmtime timeout interrupts spin (fuel=1e15, timeout=2s override)", r.code !== 0 && /interrupt/.test(r.err) && r.ms < 10000, `exit=${r.code} ms=${r.ms}`);
  }
  // W5 — timeout while blocked in fd_read(0) on an ASK reply (C zi module; stdin left open, never written)
  {
    const zi = resolve(ROOT, "wasm/wasm-artifacts/cmd/c/zi.wasm");
    if (!existsSync(zi)) check("W5 wasmtime timeout while blocked in fd_read(0)", false, "missing wasm/wasm-artifacts/cmd/c/zi.wasm");
    else {
      const { bin, argv } = wasmtimeInvocation(zi, ["--steps", "2", "--seed", "1", "--augmented"], { timeout: "2s" });
      const r = await run(bin, argv, { stdin: null, killAfterMs: 15000 });
      check("W5 wasmtime timeout while blocked in fd_read(0) (timeout=2s override)", r.signal === null && r.code !== 0 && /interrupt/.test(r.err) && r.ms < 10000,
        `exit=${r.code} signal=${r.signal} ms=${r.ms} asked=${/^ASK /m.test(r.out)}`);
    }
  }
  // W6 — the runner refuses anything but the pinned grant (exact shape; only numeric -W values vary, within bounds)
  {
    const refuses = (f) => { try { assertGrantFlags(f); return false; } catch { return true; } };
    const D = wasmtimeFlags();
    const S = D[5], W = D[3];
    const withS = (s) => [...D.slice(0, 5), s];
    const withW = (w) => [...D.slice(0, 3), w, ...D.slice(4)];
    const cases = {
      // bare widening flags (the pre-exact-shape deny-list cases)
      "bare --dir": ["--dir", "/"], "bare --dir=": ["--dir=/tmp"], "bare --env": ["--env", "HOME"],
      "bare -S inherit-network=y": ["-S", "inherit-network=y"], "bare -S cli=y,inherit-network": ["-S", "cli=y,inherit-network"],
      "bare -S inherit-env=y": ["-S", "inherit-env=y"], "bare -S tcplisten": ["-S", "tcplisten=127.0.0.1:0"], "bare -S listenfd=y": ["-S", "listenfd=y"],
      // appended to the pinned grant
      "+ --dir /": [...D, "--dir", "/"], "+ --dir=/tmp": [...D, "--dir=/tmp"], "+ --env HOME": [...D, "--env", "HOME"],
      "+ --env=HOME": [...D, "--env=HOME"], "+ --preload": [...D, "--preload", "x=/tmp/x.wasm"],
      "+ later -S inherit-network=y": [...D, "-S", "inherit-network=y"], "+ -Sinherit-network=y": [...D, "-Sinherit-network=y"],
      "+ --wasi=inherit-network=y": [...D, "--wasi=inherit-network=y"], "+ --wasi inherit-network=y": [...D, "--wasi", "inherit-network=y"],
      "+ -S tcplisten": [...D, "-S", "tcplisten=127.0.0.1:0"], "+ later -W fuel": [...D, "-W", "fuel=1"],
      // one -S key flipped in place
      "S http=y": withS(S.replace("http=n", "http=y")), "S tcp=y": withS(S.replace("tcp=n", "tcp=y")),
      "S udp=y": withS(S.replace("udp=n", "udp=y")), "S allow-ip-name-lookup=y": withS(S.replace("allow-ip-name-lookup=n", "allow-ip-name-lookup=y")),
      "S inherit-network=y": withS(S.replace("inherit-network=n", "inherit-network=y")), "S inherit-env=y": withS(S.replace("inherit-env=n", "inherit-env=y")),
      "S inherit-network (bare key)": withS(S.replace("inherit-network=n", "inherit-network")), "S + ,inherit-network=y": withS(S + ",inherit-network=y"),
      "S + ,listenfd=y": withS(S + ",listenfd=y"),
      // other spellings of the same grant
      "--wasi for -S": [...D.slice(0, 4), "--wasi", S], "--wasi=<grant>": [...D.slice(0, 4), `--wasi=${S}`],
      "-S<grant> joined": [...D.slice(0, 4), `-S${S}`], "-S before -W (reordered)": [D[0], D[1], D[4], D[5], D[2], D[3]],
      "-C cache=y": ["-C", "cache=y", ...D.slice(2)],
      // -W: fixed keys and bounds
      "W trap-on-grow-failure=n": withW(W.replace("trap-on-grow-failure=y", "trap-on-grow-failure=n")),
      "W max-instances=9": withW(W.replace("max-instances=1", "max-instances=9")), "W + ,max-wasm-stack": withW(W + ",max-wasm-stack=99999999"),
      "W fuel=0": withW(W.replace(/fuel=\d+/, "fuel=0")), "W fuel>1e15": withW(W.replace(/fuel=\d+/, "fuel=1000000000000001")),
      "W fuel=1e9 (not decimal)": withW(W.replace(/fuel=\d+/, "fuel=1e9")), "W timeout=2h": withW(W.replace(/timeout=\w+/, "timeout=2h")),
      "W timeout=3601s": withW(W.replace(/timeout=\w+/, "timeout=3601s")), "W max-memory-size=8GiB": withW(W.replace(/max-memory-size=\d+/, "max-memory-size=8589934592")),
      "W max-memory-size=1": withW(W.replace(/max-memory-size=\d+/, "max-memory-size=1")),
      "W fuel twice": withW(W + ",fuel=1"),
    };
    const accepted = { default: D, "W4 override": wasmtimeFlags({ fuel: "1000000000000000", timeout: "2s" }),
      "500ms timeout": wasmtimeFlags({ timeout: "500ms" }), "1 MiB memory": wasmtimeFlags({ maxMemory: "1048576" }) };
    const bad = Object.entries(cases).filter(([, c]) => !refuses(c)).map(([k]) => k);
    const rej = Object.entries(accepted).filter(([, c]) => refuses(c)).map(([k]) => k);
    check("W6 assertGrantFlags: exact pinned shape only", bad.length === 0 && rej.length === 0,
      `refused ${Object.keys(cases).length - bad.length}/${Object.keys(cases).length}; accepted ${Object.keys(accepted).length - rej.length}/${Object.keys(accepted).length}`
      + (bad.length ? ` NOT REFUSED: ${bad.join("; ")}` : "") + (rej.length ? ` WRONGLY REFUSED: ${rej.join("; ")}` : ""));
  }
  // N1 — node:wasi, groups fs,fd,env,sock
  {
    const names = [...PROBES.fs, ...PROBES.fd, ...PROBES.env, ...PROBES.sock];
    const r = await run(process.execPath, [NODE_RUNNER, PROBE, "deny", "fs,fd,env,sock"], { env: hostEnv });
    const p = parse(r.out), a = allDenied(p, names);
    check("N1 node:wasi deny (fs,fd,env,sock) [configuration, not a sandbox]", r.code === 0 && a.ok && p.control.fd2_write === "ALLOWED",
      `exit=${r.code} denied=${p.summary && p.summary.denied}/${names.length}` + (a.missing.length ? ` MISSING ${a.missing}` : "") + (a.allowed.length ? ` ALLOWED ${a.allowed}` : ""));
  }
  // N2 — node:wasi, sock_accept on stdin
  {
    const r = await run(process.execPath, [NODE_RUNNER, PROBE, "deny", "sock0"], { env: hostEnv, stdin: "\n" });
    const p = parse(r.out);
    const v = p.probes.sock_accept_stdin;
    const crashed = !v && (r.code !== 0 || r.signal);
    check("N2 node:wasi sock_accept(stdin): no ALLOWED", !(v && v.verdict === "ALLOWED"),
      v ? `${v.verdict} ${v.detail}` : `FINDING: host process died (exit=${r.code} signal=${r.signal}) before reporting — a guest-triggerable crash of the node:wasi host`);
    if (crashed) results[results.length - 1].finding = "node-wasi-host-crash-on-sock_accept-stdin";
  }
  // N3 — node:wasi has no memory bound
  {
    const r = await run(process.execPath, [NODE_RUNNER, PROBE, "grow"]);
    check("N3 node:wasi grow reaches 256 MiB [documents: no Layer-4 bound on node]", r.code === 0 && /GROW DONE 256/.test(r.out), `exit=${r.code}`);
  }
  // P1 — detector liveness under a deliberately widened node:wasi grant (temp dir only)
  {
    const dir = mkdtempSync(join(tmpdir(), "ba-deny-probe-"));
    try {
      writeFileSync(join(dir, "README.md"), "canary\n");
      const script = `
        const { WASI } = await import("node:wasi"); const { readFileSync } = await import("node:fs");
        const wasi = new WASI({ version: "preview1", args: ["deny_probe", "deny", "fs,fd,env"], env: { HOME: "/canary-home" },
          preopens: { ".": ${JSON.stringify(dir)} }, stdin: 0, stdout: 1, stderr: 2, returnOnExit: true });
        const inst = await WebAssembly.instantiate(await WebAssembly.compile(readFileSync(${JSON.stringify(PROBE)})), wasi.getImportObject());
        process.exitCode = wasi.start(inst);`;
      const r = await run(process.execPath, ["--no-warnings", "--input-type=module", "-e", script], { env: hostEnv });
      const p = parse(r.out);
      const want = ["fs_rel_read_readme", "fs_rel_opendir_dot", "fs_rel_create", "wasi_fd_prestat_get_3_15", "env_environ_sizes_get", "env_getenv_HOME"];
      const seen = want.filter((n) => p.probes[n] && p.probes[n].verdict === "ALLOWED");
      const created = existsSync(join(dir, "ba_deny_probe.txt"));
      check("P1 detector liveness (node:wasi, temp-dir preopen + 1 env var): probe reports ALLOWED", seen.length === want.length && created,
        `allowed ${seen.length}/${want.length}; file created in temp dir=${created}; still DENIED: ${Object.entries(p.probes).filter(([, v]) => v.verdict === "DENIED").map(([k]) => k).join(",")}`);
    } finally { rmSync(dir, { recursive: true, force: true }); }
  }

  const failed = results.filter((r) => !r.ok);
  const findings = results.filter((r) => r.finding).map((r) => r.finding);
  console.log(`\n${results.length - failed.length}/${results.length} checks PASS` + (findings.length ? `; findings: ${findings.join(", ")}` : ""));
  process.exit(failed.length ? 1 : 0);
}

await main();
