// wasm/harness/wasi-stub.mjs — WASI-preview2 imports for the conformance harness (two backends).
//
// A std-based guest (Rust, C++ with iostreams) links wasi even when its compute path never calls it —
// jco's transpiled `instantiate(getCore, imports)` still DESTRUCTURES these functions/resource classes
// at instantiation, so they must be PRESENT. The no-op `wasiImports` below satisfies that for a LIGHT
// guest (a Schelling/ZI step() performs no real I/O); a WASI-free guest (our C guest imports only the
// four capabilities) needs none of it.
//
// ENGINE-GUEST UPGRADE (Phase-0, main-ratified 2026-09-06 — Option A, resolves the F4 finding).
// An EMBEDDED-ENGINE guest (componentize-py's CPython; a JS engine) links the FULL WASI 0.2.x surface
// — `wasi:sockets/*`, `wasi:filesystem/*`, … — which jco destructures at instantiation. The no-op
// stub (a) omits `wasi:sockets/*` entirely (instantiation throws) and (b) its success-returning
// no-ops would MASK real engine init I/O and yield a false-confident pass. So for a heavy guest the
// harness must use REAL WASI. `buildWasiImports({ full })` returns the no-op stub for a light guest and
// real `@bytecodealliance/preview2-shim` for a heavy one; `run-component.mjs` detects which is needed
// from the transpiled component's import surface. If a heavy guest is run where preview2-shim is
// unresolvable, the builder FAILS LOUDLY (never a silent no-op pass). The `wasiImports` named export
// is unchanged (the demo `wasm/demo/model-hosts.mjs` imports it).
class InputStream {}
class Pollable { ready() { return true; } block() {} }
// A discarding sink. Finding F2 (2026-10-02, in-guest probe): CPython waits for write capacity
// (checkWrite -> subscribe), so the old checkWrite()=0n with no subscribe() trapped any Python stdout/stderr
// write. Advertise capacity, discard every byte, and hand back a ready Pollable; nothing reaches the process.
class OutputStream {
  checkWrite() { return 65536n; }
  write() {}
  blockingWriteAndFlush() {}
  flush() {}
  blockingFlush() {}
  subscribe() { return new Pollable(); }
}
class TerminalInput {}
class TerminalOutput {}
class IoError {}

export const wasiImports = {
  "wasi:cli/environment": { getEnvironment: () => [], getArguments: () => [], initialCwd: () => undefined },
  "wasi:cli/exit": { exit: () => { throw new Error("guest called wasi exit (unexpected in a compute step)"); } },
  "wasi:cli/stderr": { getStderr: () => new OutputStream() },
  "wasi:cli/stdin": { getStdin: () => new InputStream() },
  "wasi:cli/stdout": { getStdout: () => new OutputStream() },
  "wasi:cli/terminal-input": { TerminalInput },
  "wasi:cli/terminal-output": { TerminalOutput },
  "wasi:cli/terminal-stderr": { getTerminalStderr: () => undefined },
  "wasi:cli/terminal-stdin": { getTerminalStdin: () => undefined },
  "wasi:cli/terminal-stdout": { getTerminalStdout: () => undefined },
  "wasi:clocks/monotonic-clock": { subscribeDuration: () => new Pollable(), subscribeInstant: () => new Pollable(), now: () => 0n, resolution: () => 1n },
  "wasi:clocks/wall-clock": { now: () => ({ seconds: 0n, nanoseconds: 0 }), resolution: () => ({ seconds: 0n, nanoseconds: 0 }) },
  "wasi:io/error": { Error: IoError },
  "wasi:io/poll": { Pollable, poll: () => new Uint32Array() },
  "wasi:io/streams": { InputStream, OutputStream },
  "wasi:filesystem/types": { Descriptor: class {}, DirectoryEntryStream: class {}, filesystemErrorCode: () => undefined },
  "wasi:filesystem/preopens": { getDirectories: () => [] },
  // A StarlingMonkey (SES/Endo.js) component pulls in random + http too. random IS called at init
  // (engine entropy); http is destructured but a compute step() never calls it (empty classes suffice).
  "wasi:random/random": {
    getRandomBytes: (len) => { const n = Number(len); const a = new Uint8Array(n); for (let i = 0; i < n; i++) a[i] = (Math.imul(i + 1, 2654435761) >>> 24) & 255; return a; },
    getRandomU64: () => 0n,
  },
  "wasi:http/outgoing-handler": { handle: () => { throw new Error("guest attempted an HTTP call (unexpected in a compute step)"); } },
  "wasi:http/types": {
    Fields: class {}, FutureIncomingResponse: class {}, IncomingBody: class {}, IncomingRequest: class {},
    IncomingResponse: class {}, OutgoingBody: class {}, OutgoingRequest: class {}, OutgoingResponse: class {},
    RequestOptions: class {}, ResponseOutparam: class {},
  },
};

// ── ENGINE-GUEST WASI (real preview2-shim) ──────────────────────────────────────────────────────
// Resolve @bytecodealliance/preview2-shim (it ships with jco, a required build tool). ESM
// bare-specifier resolution does not consult the global node_modules, so locate it explicitly.
// Override with PREVIEW2_SHIM=/path/to/@bytecodealliance/preview2-shim if it lives elsewhere.
async function resolvePreview2Shim() {
  const { existsSync, realpathSync } = await import("node:fs");
  const { resolve, dirname } = await import("node:path");
  const { execSync } = await import("node:child_process");
  const candidates = [];
  if (process.env.PREVIEW2_SHIM) candidates.push(process.env.PREVIEW2_SHIM);
  // (a) the global npm root (covers a `-g` or Homebrew jco).
  try {
    const root = execSync("npm root -g", { encoding: "utf8" }).trim();
    candidates.push(resolve(root, "@bytecodealliance/preview2-shim"));
    candidates.push(resolve(root, "@bytecodealliance/jco/node_modules/@bytecodealliance/preview2-shim"));
  } catch { /* npm absent — fall through */ }
  // (b) resolve relative to the actual jco binary (covers npx/pnpm/local installs where jco is not
  //     under the global root). jco bin -> .../@bytecodealliance/jco/... so walk up to its node_modules.
  try {
    const jco = realpathSync(execSync("command -v jco", { encoding: "utf8" }).trim());
    let d = dirname(jco);
    for (let i = 0; i < 6 && d !== dirname(d); i++, d = dirname(d)) {
      candidates.push(resolve(d, "node_modules/@bytecodealliance/preview2-shim"));
      candidates.push(resolve(d, "@bytecodealliance/preview2-shim"));
    }
  } catch { /* jco not on PATH — fall through */ }
  for (const c of candidates) {
    const entry = resolve(c, "dist/nodejs/index.js");
    if (existsSync(entry)) return entry;
  }
  throw new Error(
    "engine guest needs real WASI but @bytecodealliance/preview2-shim was not found. It ships with " +
    "jco; ensure jco is installed, or set PREVIEW2_SHIM to the package directory. Searched:\n  " +
    candidates.join("\n  "),
  );
}

// Map preview2-shim's grouped exports onto the exact `wasi:<pkg>/<iface>` keys jco destructures.
function shimToWasiImports(shim) {
  const { cli, clocks, filesystem, io, random, sockets } = shim;
  return {
    "wasi:cli/environment": cli.environment, "wasi:cli/exit": cli.exit,
    "wasi:cli/stderr": cli.stderr, "wasi:cli/stdin": cli.stdin, "wasi:cli/stdout": cli.stdout,
    "wasi:cli/terminal-input": cli.terminalInput, "wasi:cli/terminal-output": cli.terminalOutput,
    "wasi:cli/terminal-stderr": cli.terminalStderr, "wasi:cli/terminal-stdin": cli.terminalStdin,
    "wasi:cli/terminal-stdout": cli.terminalStdout,
    "wasi:clocks/monotonic-clock": clocks.monotonicClock, "wasi:clocks/wall-clock": clocks.wallClock,
    "wasi:filesystem/preopens": filesystem.preopens, "wasi:filesystem/types": filesystem.types,
    "wasi:io/error": io.error, "wasi:io/poll": io.poll, "wasi:io/streams": io.streams,
    "wasi:random/random": random.random,
    "wasi:sockets/instance-network": sockets.instanceNetwork, "wasi:sockets/ip-name-lookup": sockets.ipNameLookup,
    "wasi:sockets/network": sockets.network, "wasi:sockets/tcp": sockets.tcp,
    "wasi:sockets/tcp-create-socket": sockets.tcpCreateSocket, "wasi:sockets/udp": sockets.udp,
    "wasi:sockets/udp-create-socket": sockets.udpCreateSocket,
  };
}

// Build the WASI import object the harness feeds a guest.
//   { full: false }  -> the no-op stubs above (LIGHT guest — Rust/C/Endo.js; behaviour unchanged).
//   { full: true }   -> real preview2-shim WASI (ENGINE guest — CPython/JS engine), AUTHORITY-STRIPPED
//                       (see below). Throws loudly if preview2-shim is unresolvable (never a silent
//                       no-op pass — audit F4).
// Returns { imports, backend } so the harness can report which WASI backend graded the run.
//
// AUDIT G2 — real WASI must not become an escape hatch. An engine guest is a CONFINED-tier guest: the
// only authority it may hold is its four mediated capability imports. preview2-shim's WASI is REAL, so
// before handing it over we strip every ambient authority from it: NO filesystem preopens (the guest
// can open no host path) and TCP/UDP/DNS DENIED (no network egress). The engine can still initialize
// (clocks, in-process entropy, in-memory state), but there is no reachable host FS or socket — so the
// whole-sandbox confinement claim holds even though the WASI is real, not stubbed. If preview2-shim's
// private deny/preopen helpers are ever renamed, the try/catch degrades to "no authority granted
// because none was configured in" (preview2-shim grants no preopens by default), never to a silent
// widening.
export async function buildWasiImports({ full = false } = {}) {
  if (!full) return { imports: wasiImports, backend: "no-op stub (light guest)" };
  const shim = await import((await import("node:url")).pathToFileURL(await resolvePreview2Shim()).href);
  try { shim.filesystem?._clearPreopens?.(); shim.filesystem?._setPreopens?.([]); } catch { /* no preopens by default */ }
  try { shim.sockets?._denyTcp?.(); shim.sockets?._denyUdp?.(); shim.sockets?._denyDnsLookup?.(); } catch { /* deny helpers absent */ }
  // Finding F1 (2026-10-02, in-component deny probe): preview2-shim's environment defaults to the HOST
  // process.env (the paid battery exports the API key there) and its stdout/stderr are the real process
  // streams (paid_cell's stdout is the result channel). Strip both: empty env, no args, root cwd, and the
  // guest's stdout routed to stderr so it can never write a result row. Fail closed if the setters are gone.
  const cli = shim.cli;
  // All four setters are required (fail closed): without _setCwd the guest would see the host's cwd path.
  // Runtime-checked 2026-10-02 (preview2-shim dist/nodejs): stdout and stderr then share ONE OutputStream object.
  // That is safe: stdio writes go straight to process.stderr and never consult the handle's dispose state, and
  // stdio dispose is a no-op io call, so a guest dropping one handle leaves the other writable (as it already did
  // when getStdout handed every caller the same singleton). The setters are process-wide; every call sets the same
  // stripped values, so concurrent guests in one process all see empty env/args, cwd "/" and stdout -> stderr.
  const SETTERS = ["_setEnv", "_setArgs", "_setCwd", "_setStdout"];
  const missing = SETTERS.filter((k) => typeof cli?.[k] !== "function");
  if (missing.length || typeof cli?.stderr?.getStderr !== "function")
    throw new Error(`preview2-shim lacks ${missing.join("/") || "stderr.getStderr"}: cannot strip host env/cwd/stdio (refusing full WASI)`);
  cli._setEnv({}); cli._setArgs([]); cli._setCwd("/");
  cli._setStdout(cli.stderr.getStderr());
  return {
    imports: shimToWasiImports(shim),
    backend: "@bytecodealliance/preview2-shim (engine guest; authority-stripped: no preopens, network denied, empty env/args, guest stdout -> stderr)",
  };
}
