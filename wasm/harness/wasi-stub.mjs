// wasm/harness/wasi-stub.mjs — minimal WASI-preview2 stubs for the conformance harness.
//
// A std-based guest (Rust, C++ with iostreams) links wasi even when its compute path never calls it —
// jco's transpiled `instantiate(getCore, imports)` still DESTRUCTURES these functions/resource classes
// at instantiation, so they must be PRESENT. These stubs exist to satisfy that; they intentionally do
// nothing (a Schelling/ZI step() performs no real I/O). A WASI-free guest (our C guest imports only
// the four capabilities) does not need any of this. If a guest actually exercises I/O, replace these
// with `@bytecodealliance/preview2-shim`.
class InputStream {}
class OutputStream {
  checkWrite() { return 0n; }             // never reached; placeholder shape
  write() {}
  blockingWriteAndFlush() {}
  flush() {}
  blockingFlush() {}
}
class Pollable { ready() { return true; } block() {} }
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
