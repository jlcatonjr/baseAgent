import { resolve as resolvePath } from "node:path";
// experiments/battery/wasmtime_cmd_runner.mjs — run a wasm32-wasip1 COMMAND module under the wasmtime CLI
// (P0-WASMTIME leg of P0-CMD-COMPARE) with a pinned, minimal grant and engine-enforced resource bounds.
//
//   node experiments/battery/wasmtime_cmd_runner.mjs <module.wasm> [args...]      (CLI; stdio inherited)
//   node experiments/battery/wasmtime_cmd_runner.mjs --component <composed.wasm> [run args...]   (--invoke run([...]))
//   import { wasmtimeInvocation } from "./wasmtime_cmd_runner.mjs"                  (compare_cmd_native.mjs)
//
// Reader: agents driving the P0-CMD-* legs. compare_cmd_native.mjs --runner wasmtime spawns wasmtime
// DIRECTLY with the argv built here (no node hop); the CLI form exists for manual runs and for parity.
//
// What enforces what (enforcement-layer map, report 17 §6):
//   Layer 3 (sandbox/engine): wasmtime (Cranelift) — the guest sees only its linear memory and its imports.
//   Layer 4 (resource): -W fuel=N (deterministic instruction budget; trap when exhausted), -W timeout (wall
//     clock; observed 2026-10-02 on 36.0.16, and again 2026-11-19 on 36.0.20, to interrupt the guest both in a compute
//     loop and while it is blocked in fd_read(0) waiting for an ASK reply — test_deny_probe.mjs checks both; this is an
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
// COMPONENT profile (report #17 §11.3 gap 2; wasm/scripts/build-inguest-wasmtime.sh): a composed model component holds
// several core instances (the model core, the wasi_snapshot_preview1 adapter and its shims, the decide provider), so
// max-instances=1 refuses to instantiate it. These counts are the EXACT structural need of the largest composed
// component, measured 2026-10-02 by bisection on wasmtime 36.0.16 (c/cpp/julia 10, rust 9, js/endojs 8, python 19
// core instances; 2 memories = model + provider; 4 tables), not a margin. On 36.0.20 (2026-11-19) every composed
// component still instantiates and runs under these counts (Projects/LLMWorkflowReliabilityABM/data/
// recert-wasmtime-36.0.20/); they were not re-bisected there, so they are shown sufficient, not re-shown minimal.
// They are Layer-4 count bounds, not
// authority: the -C and -S grant elements are IDENTICAL to the module profile. max-memory-size applies PER linear
// memory, so with max-memories=2 a composed component's total linear memory is bounded by 2 x max-memory-size.
const W_FIXED_COMPONENT = "trap-on-grow-failure=y,max-instances=19,max-memories=2,max-tables=4";
const W_FIXED_BY_PROFILE = Object.freeze({ module: W_FIXED, component: W_FIXED_COMPONENT });
const wFixed = (profile) => {
  if (!Object.hasOwn(W_FIXED_BY_PROFILE, profile)) throw new Error(`wasmtime_cmd_runner: unknown profile ${JSON.stringify(profile)}`);
  return W_FIXED_BY_PROFILE[profile];
};
// Sane bounds for the variable -W values (inclusive). fuel <= 1e15 admits test_deny_probe W4's "fuel effectively
// unlimited" override; max-memory-size <= 4 GiB is the wasm32 linear-memory ceiling; timeout 1 ms .. 1 h.
export const LIMIT_BOUNDS = Object.freeze({ fuel: [1n, 10n ** 15n], maxMemory: [65536n, 4294967296n], timeoutMs: [1n, 3600000n] });

export function wasmtimeFlags(limits = {}, profile = "module") {
  const L = {
    fuel: process.env.BA_WASMTIME_FUEL || DEFAULT_LIMITS.fuel,
    maxMemory: process.env.BA_WASMTIME_MAXMEM || DEFAULT_LIMITS.maxMemory,
    timeout: process.env.BA_WASMTIME_TIMEOUT || DEFAULT_LIMITS.timeout,
    ...limits,
  };
  return [
    "-C", GRANT_C,
    "-W", `fuel=${L.fuel},timeout=${L.timeout},max-memory-size=${L.maxMemory},${wFixed(profile)}`,
    "-S", GRANT_S,
  ];
}

// EXACT-SHAPE grant check (security condition; replaces a deny-list that missed http=y/tcp=y/udp=y,
// allow-ip-name-lookup=y, the --wasi= and -S<opts> spellings, a later -S overriding an earlier one, --preload, ...).
// `flags` must equal wasmtimeFlags({fuel, timeout, maxMemory}) element for element, where the three values are read
// back from the candidate's own -W argument and must be plain decimals (timeout: <n>ms | <n>s) inside LIMIT_BOUNDS.
// Any other flag, spelling, order, repetition or value is refused. Throws on violation; returns true.
// `profile` (default "module", the command route) selects the fixed -W tail; "component" is the composed-component
// tail above. The -C and -S elements are the same pinned strings in both profiles.
export function assertGrantFlags(flags, profile = "module") {
  const refuse = (why) => { throw new Error(`wasmtime_cmd_runner: refused grant flags (${why}): ${JSON.stringify(flags)}`); };
  if (!Array.isArray(flags) || flags.length !== 6 || !flags.every((f) => typeof f === "string")) refuse("not the pinned 6-element shape");
  const m = /^fuel=(\d+),timeout=(\d+)(ms|s),max-memory-size=(\d+),(.*)$/.exec(flags[3]);
  if (!m) refuse("-W is not fuel=<n>,timeout=<n>(ms|s),max-memory-size=<n>,...");
  const inB = (v, [lo, hi]) => v >= lo && v <= hi;
  const fuel = BigInt(m[1]), tms = BigInt(m[2]) * (m[3] === "s" ? 1000n : 1n), mem = BigInt(m[4]);
  if (!inB(fuel, LIMIT_BOUNDS.fuel)) refuse(`fuel ${m[1]} outside [${LIMIT_BOUNDS.fuel.join(", ")}]`);
  if (!inB(tms, LIMIT_BOUNDS.timeoutMs)) refuse(`timeout ${m[2]}${m[3]} outside [1ms, 3600s]`);
  if (!inB(mem, LIMIT_BOUNDS.maxMemory)) refuse(`max-memory-size ${m[4]} outside [${LIMIT_BOUNDS.maxMemory.join(", ")}]`);
  const want = wasmtimeFlags({ fuel: m[1], timeout: m[2] + m[3], maxMemory: m[4] }, profile);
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

// ---- composed in-guest components under --invoke (report #17 §11.3 gap 2) ----------------------------------------
// A model-guest component exports run(args: list<string>) -> result<string,string>; the wasmtime CLI calls it with
// `--invoke 'run(["a","b"])'` (a WAVE value) and prints the result as `ok("END ...")` / `err("...")`.
// Arguments are restricted to a charset that needs no WAVE escaping (no quote, backslash, space or control char), so
// the expression is built and checked by exact shape: anything else is refused, never escaped.
const INVOKE_ARG = /^[A-Za-z0-9_.\/=:+-]*$/;
const INVOKE_EXPR = /^run\(\[(?:"[A-Za-z0-9_.\/=:+-]*"(?:,"[A-Za-z0-9_.\/=:+-]*")*)?\]\)$/;
export function invokeExpr(args = []) {
  for (const a of args) if (typeof a !== "string" || !INVOKE_ARG.test(a)) throw new Error(`wasmtime_cmd_runner: refused --invoke arg ${JSON.stringify(a)}`);
  return `run([${args.map((a) => `"${a}"`).join(",")}])`;
}
export function assertInvokeExpr(expr) {
  if (typeof expr !== "string" || !INVOKE_EXPR.test(expr)) throw new Error(`wasmtime_cmd_runner: refused --invoke expression ${JSON.stringify(expr)}`);
  return true;
}
// { bin, flags, expr, argv } for spawn(bin, argv): wasmtime run <component-profile flags> --invoke <expr> <component>.
// No --argv0 (the component's args are run()'s parameter, not WASI argv); stdin should be closed or /dev/null.
export function wasmtimeComponentInvocation(compPath, args = [], limits = {}) {
  const bin = resolveWasmtime();
  if (!bin) throw new Error("wasmtime not found (set BA_WASMTIME or install to ~/.local/bin/wasmtime)");
  const flags = wasmtimeFlags(limits, "component");
  assertGrantFlags(flags, "component");
  const expr = invokeExpr(args);
  assertInvokeExpr(expr);
  return { bin, flags, expr, argv: ["run", ...flags, "--invoke", expr, compPath] };
}
// Parse the CLI's printout of run()'s result: { ok: "<END line>", guestLines } | { err: "<message>", guestLines }
// | { error: "<why>", anomaly?: "<kind>", resultLines? }.
// Stdio 0/1/2 is in the pinned grant, so the GUEST's stdout shares this stream with the CLI's result line, and a guest
// can print text shaped like `ok("END ...")` before the real one. The CLI prints the result LAST (after run() returns),
// and it escapes the returned string (no raw newline or quote can appear inside it), so a guest cannot splice into or
// follow the real line on a clean exit. The rule: only the FINAL invoke-result-shaped line is a candidate; it must be the
// last non-empty stdout line; and a stdout with MORE THAN ONE such line is rejected as a guest-output anomaly (a forged
// earlier line is never read as the result, and the run is not trusted). Other guest stdout lines are counted
// (guestLines), not parsed; a caller certifying a silent model should require guestLines === 0. This parser cannot see
// the exit code: a trap after a forged line leaves one shaped, final line, so callers MUST also require exit 0.
const INVOKE_RESULT_LINE = /^(ok|err)\("((?:[^"\\\n]|\\.)*)"\)$/;
export function parseInvokeResult(stdout) {
  const lines = String(stdout).split(/\r?\n/).map((l) => l.trim());
  while (lines.length && lines[lines.length - 1] === "") lines.pop();
  const shaped = lines.flatMap((l, i) => (INVOKE_RESULT_LINE.test(l) ? [i] : []));
  const tail = lines.slice(-3).join("\\n").slice(0, 200);
  if (shaped.length === 0) return { error: `unrecognised --invoke output: ${tail}` };
  if (shaped.length > 1) return { error: `guest-output anomaly: ${shaped.length} invoke-result-shaped lines on stdout (a guest printed a forged result line)`,
    anomaly: "multiple-invoke-result-lines", resultLines: shaped.length };
  const at = shaped[0];
  if (at !== lines.length - 1) return { error: `guest-output anomaly: the invoke-result-shaped line is not the final stdout line: ${tail}`,
    anomaly: "result-line-not-final", resultLines: 1 };
  const m = INVOKE_RESULT_LINE.exec(lines[at]);
  const v = m[2].replace(/\\(.)/g, (_, c) => (c === "n" ? "\n" : c === "t" ? "\t" : c));
  const guestLines = lines.slice(0, at).filter((l) => l !== "").length;
  return m[1] === "ok" ? { ok: v, guestLines } : { err: v, guestLines };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const component = process.argv[2] === "--component";
  const [modPath, ...args] = process.argv.slice(component ? 3 : 2);
  if (!modPath) { process.stderr.write("usage: node wasmtime_cmd_runner.mjs [--component] <module.wasm | composed.wasm> [args...]\n"); process.exit(2); }
  // P0-SEC hardening: a path beginning with "-" (e.g. "--dir=/") would be parsed by wasmtime as a flag.
  // Resolve to an absolute path so it can never start with "-".
  const absMod = resolvePath(modPath);
  const { bin, argv } = component ? wasmtimeComponentInvocation(absMod, args) : wasmtimeInvocation(absMod, args);
  const child = spawn(bin, argv, { stdio: [component ? "ignore" : "inherit", "inherit", "inherit"], env: {} });
  child.on("exit", (code, sig) => { process.exitCode = code ?? (sig ? 128 : 1); });
}
