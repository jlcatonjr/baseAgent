// experiments/battery/wasmtime_cmd_runner.mjs — run a wasm32-wasip1 COMMAND module under the wasmtime CLI
// (P0-WASMTIME leg of P0-CMD-COMPARE) with a pinned, minimal grant and engine-enforced resource bounds.
//
//   node experiments/battery/wasmtime_cmd_runner.mjs <module.wasm> [args...]      (CLI; stdio inherited)
//   import { wasmtimeInvocation } from "./wasmtime_cmd_runner.mjs"                  (compare_cmd_native.mjs)
//
// Reader: agents driving the P0-CMD-* legs. compare_cmd_native.mjs --runner wasmtime spawns wasmtime
// DIRECTLY with the argv built here (no node hop); the CLI form exists for manual runs and for parity.
//
// What enforces what (enforcement-layer map, report 17 §6):
//   Layer 3 (sandbox/engine): wasmtime (Cranelift) — the guest sees only its linear memory and its imports.
//   Layer 4 (resource): -W fuel=N (deterministic instruction budget; trap when exhausted), -W timeout (wall
//     clock; observed 2026-10-02 on 36.0.16 to interrupt the guest both in a compute loop and while it is
//     blocked in fd_read(0) waiting for an ASK reply — test_deny_probe.mjs checks both; this is an
//     observation of the default preview2-backed p1 implementation, not a documented guarantee), -W max-memory-size + trap-on-grow-failure
//     (StoreLimits: linear memory cap; a grow beyond it traps), max-instances/memories/tables = 1.
//   Layer 5 (policy / grant): NO --dir (no preopened directory, so path_open has no capability to resolve
//     against), NO --env and inherit-env=n (empty environment), inherit-network=n, tcp=n, udp=n,
//     allow-ip-name-lookup=n, http=n (no socket authority). stdio 0/1/2 only. -C cache=n keeps the host from
//     writing its compiled-module cache (hermetic runs; a host-side choice, not a guest property).
// This is NOT a Layer-1/2 (structural/WIT) claim: the modules still IMPORT path_open, environ_get, etc.
// (see wasm/allowlists/cmd-wasip1.json); denial comes from the empty grant, enforced by the runtime.
//
// Security condition (references/security-decisions.log.csv, D5/D6 row): never --dir, --env or
// -S inherit-network. assertGrantFlags() enforces it by EXACT SHAPE before spawning: the flags must be this file's
// pinned grant with only the numeric fuel/timeout/max-memory-size values varied (within LIMIT_BOUNDS).
//
// Limits were sized on 2026-10-02 by bisection against the wave-1 artifacts (40 steps, seed 1, stdin EOF):
// worst fuel ~1.4e9 (cpp zi), worst memory ~2.9 MiB (cpp schelling). Pinned with margin: fuel 1e10,
// memory 64 MiB, timeout 120 s. Override with BA_WASMTIME_FUEL / BA_WASMTIME_MAXMEM / BA_WASMTIME_TIMEOUT.
import { spawn, execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { basename } from "node:path";

export const DEFAULT_LIMITS = Object.freeze({ fuel: "10000000000", maxMemory: "67108864", timeout: "120s" });

export function resolveWasmtime() {
  const cands = [process.env.BA_WASMTIME, process.env.HOME && `${process.env.HOME}/.local/bin/wasmtime`].filter(Boolean);
  for (const c of cands) if (existsSync(c)) return c;
  try { return execFileSync("/usr/bin/which", ["wasmtime"], { encoding: "utf8" }).trim() || null; } catch { return null; }
}

export function wasmtimeVersion(bin = resolveWasmtime()) {
  try { return execFileSync(bin, ["--version"], { encoding: "utf8" }).trim(); } catch { return null; }
}

// The pinned grant. Only the three numeric -W values (fuel, timeout, max-memory-size) may vary, within LIMIT_BOUNDS.
const GRANT_C = "cache=n";
const GRANT_S = "cli=y,inherit-env=n,inherit-network=n,tcp=n,udp=n,allow-ip-name-lookup=n,http=n";
const W_FIXED = "trap-on-grow-failure=y,max-instances=1,max-memories=1,max-tables=1";
// Sane bounds for the variable -W values (inclusive). fuel <= 1e15 admits test_deny_probe W4's "fuel effectively
// unlimited" override; max-memory-size <= 4 GiB is the wasm32 linear-memory ceiling; timeout 1 ms .. 1 h.
export const LIMIT_BOUNDS = Object.freeze({ fuel: [1n, 10n ** 15n], maxMemory: [65536n, 4294967296n], timeoutMs: [1n, 3600000n] });

export function wasmtimeFlags(limits = {}) {
  const L = {
    fuel: process.env.BA_WASMTIME_FUEL || DEFAULT_LIMITS.fuel,
    maxMemory: process.env.BA_WASMTIME_MAXMEM || DEFAULT_LIMITS.maxMemory,
    timeout: process.env.BA_WASMTIME_TIMEOUT || DEFAULT_LIMITS.timeout,
    ...limits,
  };
  return [
    "-C", GRANT_C,
    "-W", `fuel=${L.fuel},timeout=${L.timeout},max-memory-size=${L.maxMemory},${W_FIXED}`,
    "-S", GRANT_S,
  ];
}

// EXACT-SHAPE grant check (security condition; replaces a deny-list that missed http=y/tcp=y/udp=y,
// allow-ip-name-lookup=y, the --wasi= and -S<opts> spellings, a later -S overriding an earlier one, --preload, ...).
// `flags` must equal wasmtimeFlags({fuel, timeout, maxMemory}) element for element, where the three values are read
// back from the candidate's own -W argument and must be plain decimals (timeout: <n>ms | <n>s) inside LIMIT_BOUNDS.
// Any other flag, spelling, order, repetition or value is refused. Throws on violation; returns true.
export function assertGrantFlags(flags) {
  const refuse = (why) => { throw new Error(`wasmtime_cmd_runner: refused grant flags (${why}): ${JSON.stringify(flags)}`); };
  if (!Array.isArray(flags) || flags.length !== 6 || !flags.every((f) => typeof f === "string")) refuse("not the pinned 6-element shape");
  const m = /^fuel=(\d+),timeout=(\d+)(ms|s),max-memory-size=(\d+),(.*)$/.exec(flags[3]);
  if (!m) refuse("-W is not fuel=<n>,timeout=<n>(ms|s),max-memory-size=<n>,...");
  const inB = (v, [lo, hi]) => v >= lo && v <= hi;
  const fuel = BigInt(m[1]), tms = BigInt(m[2]) * (m[3] === "s" ? 1000n : 1n), mem = BigInt(m[4]);
  if (!inB(fuel, LIMIT_BOUNDS.fuel)) refuse(`fuel ${m[1]} outside [${LIMIT_BOUNDS.fuel.join(", ")}]`);
  if (!inB(tms, LIMIT_BOUNDS.timeoutMs)) refuse(`timeout ${m[2]}${m[3]} outside [1ms, 3600s]`);
  if (!inB(mem, LIMIT_BOUNDS.maxMemory)) refuse(`max-memory-size ${m[4]} outside [${LIMIT_BOUNDS.maxMemory.join(", ")}]`);
  const want = wasmtimeFlags({ fuel: m[1], timeout: m[2] + m[3], maxMemory: m[4] });
  const at = want.findIndex((w, i) => w !== flags[i]);
  if (at !== -1) refuse(`element ${at} is ${JSON.stringify(flags[at])}, pinned ${JSON.stringify(want[at])}`);
  return true;
}

// { bin, argv } for spawn(bin, argv): wasmtime run <flags> --argv0 <name> <module> [args...]
// argv0 = module basename without .wasm, identical to wasi_cmd_runner.mjs, so guest-visible argv matches.
export function wasmtimeInvocation(modPath, args = [], limits = {}) {
  const bin = resolveWasmtime();
  if (!bin) throw new Error("wasmtime not found (set BA_WASMTIME or install to ~/.local/bin/wasmtime)");
  const flags = wasmtimeFlags(limits);
  assertGrantFlags(flags);
  return { bin, flags, argv: ["run", ...flags, "--argv0", basename(modPath).replace(/\.wasm$/, ""), modPath, ...args] };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [modPath, ...args] = process.argv.slice(2);
  if (!modPath) { process.stderr.write("usage: node wasmtime_cmd_runner.mjs <module.wasm> [args...]\n"); process.exit(2); }
  const { bin, argv } = wasmtimeInvocation(modPath, args);
  const child = spawn(bin, argv, { stdio: "inherit", env: {} });
  child.on("exit", (code, sig) => { process.exitCode = code ?? (sig ? 128 : 1); });
}
