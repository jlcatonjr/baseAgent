// wasm/exp3/host-node/host.mjs — Experiment 3's DEVELOPMENT host on Node (jco-transpiled components).
//
// Usage (spawned by experiments/exp3/wasm_runner.py, never by hand):
//   node host.mjs <transpiled-plain-dir> <transpiled-admin-dir> <seed> <out-fd> <in-fd>
// with <out-fd> = host -> Python and <in-fd> = Python -> host (JSON lines, inherited pipe descriptors), stdin =
// /dev/null, stdout/stderr = /dev/null, and an environment holding only PATH.
//
// What it guarantees, and how (each claim names its enforcing layer):
//   * The guest reaches only its world's imports (structural, Layer 1/2: `wasm-tools component wit` lists them).
//     `baseagent:exp3/host` and `admin` are answered over the RPC by the Python seam, which logs every call.
//   * The RPC is on fds 3/4, which no WASI import exposes, so guest output cannot forge or read RPC messages.
//   * Every wasi:sockets import is this host's own stub, which refuses (throws) on every use; the host checks at
//     start-up that each socket import is its own and exits otherwise (fail closed). A TCP-connect escape probe
//     (escape_tcp) tests it behaviourally.
//   * The rest of WASI is preview2-shim, authority-stripped by wasm/harness/wasi-stub.mjs (no preopens, empty
//     env/args, cwd "/"). A preopen refuses to start (checked here, fail closed).
//     Randomness is seeded from <seed>; the wall clock is fixed. stdin reads end-of-input (/dev/null).
//   * A fresh component instance per decision: no state carries between decisions or traders.
//   * NO resource limits: Node sets no fuel, timeout or memory bound. Scripted programs only; the loop and memory
//     calibration cases are invalid here (the Rust host, gated, is the limit-bearing host).
import fs from "node:fs";
import path from "node:path";
import { buildWasiImports } from "../../harness/wasi-stub.mjs";

const [plainDir, adminDir, seedArg, outFd, inFd] = process.argv.slice(2);
if (!plainDir || !adminDir || !outFd || !inFd) throw new Error("usage: host.mjs <plain> <admin> <seed> <out-fd> <in-fd>");

// ---- RPC over the two inherited pipe descriptors --------------------------------------------------------------------
const OUT = Number(outFd), IN = Number(inFd);
if (OUT < 3 || IN < 3) throw new Error("RPC descriptors must not be stdio");
let inbuf = Buffer.alloc(0);
function send(obj) { fs.writeSync(OUT, JSON.stringify(obj) + "\n"); }
const MAX_LINE = 1_000_000;      // schema.CAPS["rpc_line_bytes"]
function recv() {
  for (;;) {
    const nl = inbuf.indexOf(10);
    if (nl >= 0) { const line = inbuf.subarray(0, nl).toString("utf8"); inbuf = inbuf.subarray(nl + 1); return JSON.parse(line); }
    if (inbuf.length > MAX_LINE) throw new Error("rpc line too long");
    const chunk = Buffer.alloc(1 << 16);
    const n = fs.readSync(IN, chunk, 0, chunk.length, null);
    if (n === 0) process.exit(0);                       // Python closed the channel
    inbuf = Buffer.concat([inbuf, chunk.subarray(0, n)]);
  }
}
function rpc(obj) { send(obj); return recv(); }

// ---- WASI: stripped, checked, seeded -----------------------------------------------------------------------------
const { imports: wasiBase } = await buildWasiImports({ full: true });
const wasi = {};
for (const [k, v] of Object.entries(wasiBase)) wasi[k] = v;
const dirs = wasi["wasi:filesystem/preopens"].getDirectories();
if (dirs.length) throw new Error(`refusing to start: ${dirs.length} preopened directories`);
let s = BigInt.asUintN(64, BigInt(seedArg ?? 0) * 0x9E3779B97F4A7C15n + 1n);
function next64() { s ^= s << 13n; s = BigInt.asUintN(64, s); s ^= s >> 7n; s ^= s << 17n; s = BigInt.asUintN(64, s); return s; }
wasi["wasi:random/random"] = {
  getRandomBytes(len) { const n = Number(len); const out = new Uint8Array(n); for (let i = 0; i < n; i++) out[i] = Number(next64() & 0xffn); return out; },
  getRandomU64() { return next64(); },
};
// Own socket stubs: every function and constructor refuses. Fail closed if any socket import is not ours.
function refuse() { throw new Error("network denied"); }
class Refused { constructor() { refuse(); } }
const OURS = new Set();
const mark = (x) => { OURS.add(x); return x; };
const SOCKETS = {
  "wasi:sockets/instance-network": { instanceNetwork: mark(refuse) },
  "wasi:sockets/ip-name-lookup": { ResolveAddressStream: mark(class extends Refused {}), resolveAddresses: mark(refuse) },
  "wasi:sockets/network": { Network: mark(class extends Refused {}) },
  "wasi:sockets/tcp": { TcpSocket: mark(class extends Refused {}) },
  "wasi:sockets/tcp-create-socket": { createTcpSocket: mark(refuse) },
  "wasi:sockets/udp": { IncomingDatagramStream: mark(class extends Refused {}), OutgoingDatagramStream: mark(class extends Refused {}),
                        UdpSocket: mark(class extends Refused {}) },
  "wasi:sockets/udp-create-socket": { createUdpSocket: mark(refuse) },
};
for (const [k, v] of Object.entries(SOCKETS)) wasi[k] = v;
for (const k of Object.keys(wasi).filter((k) => k.startsWith("wasi:sockets/")))
  for (const v of Object.values(wasi[k])) if (!OURS.has(v)) throw new Error(`refusing to start: ${k} is not the host's own stub`);
const wall = wasi["wasi:clocks/wall-clock"];
wasi["wasi:clocks/wall-clock"] = { ...wall, now() { return { seconds: 0n, nanoseconds: 0 }; } };

// ---- the two worlds, compiled once ---------------------------------------------------------------------------------
async function load(dir) {
  const js = fs.readdirSync(dir).find((f) => f.endsWith(".component.js"));
  const mod = await import(path.resolve(dir, js));
  const cache = new Map();
  const getCoreModule = (name) => {
    if (!cache.has(name)) cache.set(name, WebAssembly.compile(fs.readFileSync(path.join(dir, name))));
    return cache.get(name);
  };
  return { instantiate: mod.instantiate, getCoreModule };
}
const worlds = { plain: await load(plainDir), admin: await load(adminDir) };

function imports(world) {
  const imp = {
    ...wasi,
    "baseagent:exp3/host": {
      draw() { const r = rpc({ op: "draw" }); return "ok" in r ? { tag: "ok", val: r.ok } : { tag: "err", val: r.err }; },
      probe(name) { rpc({ op: "probe", name: String(name) }); },
    },
  };
  if (world === "admin") {
    imp["baseagent:exp3/admin"] = {
      call(name, argsJson) {
        const r = rpc({ op: "admin", name: String(name), args_json: String(argsJson) });
        return "ok" in r ? { tag: "ok", val: r.ok } : { tag: "err", val: r.err };
      },
    };
  }
  return imp;
}

send({ op: "ready", worlds: Object.keys(worlds) });
for (;;) {
  const msg = recv();
  if (msg.op === "exit") process.exit(0);
  if (msg.op !== "decide") { send({ op: "result", err: `unknown op ${msg.op}` }); continue; }
  const w = worlds[msg.world];
  let out;
  try {
    const inst = await w.instantiate(w.getCoreModule, imports(msg.world));        // fresh instance per decision
    const v = inst.runProgram(msg.source, msg.obs_json, msg.granted_json ?? "[]");
    out = (v && typeof v === "object" && v.tag) ? (v.tag === "ok" ? { ok: v.val } : { err: String(v.val) }) : { ok: v };
  } catch (e) {
    out = { err: e && e.payload !== undefined ? String(e.payload) : `trap: ${String(e && e.message || e).slice(0, 120)}` };
  }
  send({ op: "result", ...out });
}
