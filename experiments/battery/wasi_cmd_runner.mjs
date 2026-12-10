// experiments/battery/wasi_cmd_runner.mjs — run a wasm32-wasip1 COMMAND module under node:wasi (P0-CMD-COMPARE).
//
//   node experiments/battery/wasi_cmd_runner.mjs <module.wasm> [args...]
//
// Reader: agents driving the P0-CMD-* legs through native_augmented_host.mjs::runNativeAugmented
// (cmd = process.execPath, pre = [this file, module.wasm]).
//
// Grant: WASI preview1 with argv = [<module basename>, ...args], an EMPTY environment, NO preopened
// directories, and fds 0/1/2 passed through to this process's stdin/stdout/stderr. The module's exit code
// (proc_exit, or 0 when _start returns) becomes this process's exit code. A trap exits 134 with the
// error on stderr.
//
// NOT A SANDBOX. The Node.js documentation for node:wasi states that it does not provide the security
// properties of a sandbox and must not be used to run untrusted code (Node.js docs, "WASI" module,
// "Security" note; citation to be registered via @reference-manager). The empty grant above is a POLICY
// choice of this runner (Layer 5), not an enforced confinement: a confinement claim for a command module
// needs wasmtime (decision D6), where the same grant is enforced by the runtime. The engine is V8
// (Layer 3); there are no fuel/memory bounds here (Layer 4 is absent on node).
//
// Line-buffered request/response over pipes (the ASK protocol): the module writes "ASK ...", then blocks
// in fd_read(0) until the host writes the reply line. node:wasi (uvwasi) implements fd_read with a
// synchronous read(2) on fd 0, so this works only if fd 0 is in BLOCKING mode. libuv puts a child's stdio
// fds 0-2 into blocking mode at spawn, and this runner never touches process.stdin (which would make fd 0
// non-blocking). Defensive check: should fd_read(0) ever return EAGAIN (errno 6) — e.g. the runner is
// started with an inherited non-blocking fd 0 — the wrapper below waits (Atomics.wait, 1 ms) and retries
// instead of handing EAGAIN to the module, whose libc would treat it as EOF and silently fall back to the
// rule. Retries are counted and reported on stderr at exit when non-zero (BA_WASI_RUNNER_DEBUG=1 always
// reports).
import { readFileSync } from "node:fs";
import { basename } from "node:path";

// node:wasi emits an ExperimentalWarning on load; keep stderr clean for the comparison harness.
const emit = process.emitWarning;
process.emitWarning = (w, ...rest) => {
  const type = typeof rest[0] === "string" ? rest[0] : rest[0] && rest[0].type;
  if (type === "ExperimentalWarning" && /WASI/i.test(String(w))) return;
  return emit.call(process, w, ...rest);
};
const { WASI } = await import("node:wasi");

const [modPath, ...args] = process.argv.slice(2);
if (!modPath) { process.stderr.write("usage: node wasi_cmd_runner.mjs <module.wasm> [args...]\n"); process.exit(2); }

const wasi = new WASI({
  version: "preview1",
  args: [basename(modPath).replace(/\.wasm$/, ""), ...args],
  env: {},
  preopens: {},
  stdin: 0, stdout: 1, stderr: 2,
  returnOnExit: true,
});

const imports = wasi.getImportObject();
const p1 = imports.wasi_snapshot_preview1;
const EAGAIN = 6;   // WASI preview1 errno `again`
const sleeper = new Int32Array(new SharedArrayBuffer(4));
let eagainRetries = 0;
const fdRead = p1.fd_read;
p1.fd_read = (fd, iovs, iovsLen, nread) => {
  for (;;) {
    const rc = fdRead(fd, iovs, iovsLen, nread);
    if (rc !== EAGAIN || fd !== 0) return rc;
    eagainRetries++;
    Atomics.wait(sleeper, 0, 0, 1);
  }
};

const mod = await WebAssembly.compile(readFileSync(modPath));
const instance = await WebAssembly.instantiate(mod, imports);
let code;
try {
  code = wasi.start(instance);
} catch (e) {
  process.stderr.write(`wasi_cmd_runner: trap in ${basename(modPath)}: ${e && e.message ? e.message : e}\n`);
  code = 134;
}
if (eagainRetries > 0 || process.env.BA_WASI_RUNNER_DEBUG === "1") {
  process.stderr.write(`wasi_cmd_runner: fd_read(0) EAGAIN retries=${eagainRetries}\n`);
}
process.exitCode = code ?? 0;
