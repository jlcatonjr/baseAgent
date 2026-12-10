// live-server.mjs — a LOCAL backend for the viz that runs the NATIVE model implementations LIVE
// (unsandboxed OS processes — the "insecure" tier) so their execution speed can be compared against
// one another and against the in-browser engines. It also serves the static viz.
//
//   node viz/live-server.mjs [port]        # default port 8777, then open http://localhost:8777/viz/
//
// Endpoint:  GET /live?lang=<c|cpp|rust|julia|python>&model=<schelling|sugarscape|zi|axtell|dga>&<params>
//   Spawns the matching binary in its `--stream` mode and relays its NDJSON stdout to the browser as
//   Server-Sent Events (one SSE `data:` line per NDJSON line). The stream is:
//     {"kind":"meta", model, grid?, cell_kind?, legend?}      one header line
//     {"kind":"frame", t, dt_us, cells?, agents?, scalars?}   one per tick (dt_us = the model's OWN
//                                                             compute microseconds for that tick)
//     {"kind":"done", ticks, total_us}                        one footer line
//   The browser measures nothing itself — it reads dt_us, so the comparison is of the IMPLEMENTATION,
//   not the network or the renderer.
//
// SECURITY: this spawns local native processes with argv the browser supplies (numbers/enums only,
// validated below). Run it ONLY on a trusted machine for local development. It is deliberately NOT a
// production server.

import { createServer } from "node:http";
import { spawn } from "node:child_process";
import { readFile, stat } from "node:fs/promises";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = normalize(join(fileURLToPath(import.meta.url), "..", ".."));   // repo root
const PORT = Number(process.argv[2]) || 8777;

// Browser model id -> the per-language binary/script basename (they differ: Rust abbreviates a couple).
const BIN = {
  c:     { schelling: "schelling", sugarscape: "sugarscape", zi: "zi_traders", axtell: "axtell_firms", dga: "dga" },
  cpp:   { schelling: "schelling", sugarscape: "sugarscape", zi: "zi_traders", axtell: "axtell_firms", dga: "dga" },
  rust:  { schelling: "schelling", sugarscape: "sugarscape", zi: "zi_traders", axtell: "axtell_firms", dga: "dga" },
  julia: { schelling: "schelling", sugarscape: "sugarscape", zi: "zi_traders", axtell: "axtell_firms", dga: "dga" },
  python:{ schelling: "schelling", sugarscape: "sugarscape", zi: "zi",         axtell: "axtell",        dga: "dga" },
};
// (lang, model) -> {cmd, args}. Per-run params are appended by `streamArgs` (validated numbers/enums).
const NATIVE = {
  c:    (b) => ({ cmd: join(ROOT, "ports/c/build", b), args: ["--stream"] }),
  cpp:  (b) => ({ cmd: join(ROOT, "ports/cpp/build", b), args: ["--stream"] }),
  rust: (b) => ({ cmd: join(ROOT, "ports/rust/target/release", b), args: ["--stream"] }),
  julia:(b) => ({ cmd: "julia", args: [join(ROOT, `ports/julia/models/${b}.jl`), "--stream"] }),
  python:(b)=> ({ cmd: "python3", args: [join(ROOT, "viz/stream_model.py"), b, "--stream"] }),
};

// Whitelist of accepted stream params → the flag the binaries understand. Values are validated numeric
// or from a small enum; nothing free-form ever reaches argv.
function streamArgs(q) {
  const out = [];
  const num = (k, flag) => { const v = q.get(k); if (v != null && v !== "" && Number.isFinite(+v)) out.push(flag, String(+v)); };
  num("seed", "--seed"); num("n", "--n"); num("steps", "--steps");
  num("crossover", "--crossover"); num("basicFrac", "--basic-frac"); num("threshold", "--threshold");
  num("numTypes", "--num-types"); num("pctVacant", "--pct-vacant");   // Schelling N-type + vacancy parity
  if (q.get("split") === "1") out.push("--split");
  if (q.get("basic") === "1") out.push("--basic");
  if (q.get("evolveBreed") === "1") out.push("--evolve-breed");
  return out;
}

const MIME = { ".html": "text/html", ".mjs": "text/javascript", ".js": "text/javascript",
  ".css": "text/css", ".json": "application/json", ".wasm": "application/wasm", ".svg": "image/svg+xml",
  ".map": "application/json" };

function sseHeaders(res) {
  res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-cache",
    "Connection": "keep-alive", "Access-Control-Allow-Origin": "*", "X-Accel-Buffering": "no" });
}

export async function handleRequest(req, res) {
  const url = new URL(req.url, `http://localhost:${PORT}`);

  // ---- live execution stream ------------------------------------------------------------------
  if (url.pathname === "/live") {
    const lang = url.searchParams.get("lang"), model = url.searchParams.get("model");
    const bin = BIN[lang] && BIN[lang][model];
    if (!NATIVE[lang] || !bin) { res.writeHead(400).end("bad lang/model"); return; }
    const { cmd, args } = NATIVE[lang](bin);
    const argv = [...args, ...streamArgs(url.searchParams)];
    sseHeaders(res);
    let child;
    try { child = spawn(cmd, argv, { cwd: ROOT }); }
    catch (e) { res.write(`data: ${JSON.stringify({ kind: "error", message: String(e) })}\n\n`); res.end(); return; }
    res.write(`event: hello\ndata: ${JSON.stringify({ lang, model, cmd: cmd.replace(ROOT, "."), argv })}\n\n`);
    let buf = "";
    // Backpressure: uncapped ("continuous") native runs can compute frames faster than the SSE
    // socket drains (a fast C run especially). When res.write() reports the socket buffer is full,
    // PAUSE the child's stdout so the OS pipe throttles the process, and RESUME on "drain". This
    // bounds Node's memory on an unbounded run; the child is still SIGKILLed on client disconnect.
    child.stdout.on("data", (chunk) => {
      buf += chunk;
      let nl; while ((nl = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, nl).trim(); buf = buf.slice(nl + 1);
        if (line && !res.write(`data: ${line}\n\n`)) {   // one NDJSON line -> one SSE event
          child.stdout.pause();
          res.once("drain", () => { try { child.stdout.resume(); } catch { /* child gone */ } });
        }
      }
    });
    let errbuf = "";
    child.stderr.on("data", (c) => { errbuf += c; });
    child.on("error", (e) => { res.write(`data: ${JSON.stringify({ kind: "error", message: String(e) })}\n\n`); res.end(); });
    child.on("close", (code) => {
      if (buf.trim()) res.write(`data: ${buf.trim()}\n\n`);
      if (code !== 0) res.write(`data: ${JSON.stringify({ kind: "error", code, stderr: errbuf.slice(0, 2000) })}\n\n`);
      res.write("event: end\ndata: {}\n\n"); res.end();
    });
    req.on("close", () => { try { child.kill("SIGKILL"); } catch { /* already gone */ } });
    return;
  }

  // ---- static files (serve the whole repo so ../ports, ../wasm imports resolve) ---------------
  let p = decodeURIComponent(url.pathname);
  if (p === "/" || p === "") p = "/viz/index.html";
  const abs = normalize(join(ROOT, p));
  if (!abs.startsWith(ROOT)) { res.writeHead(403).end("no"); return; }   // path-traversal guard
  try {
    const s = await stat(abs);
    const file = s.isDirectory() ? join(abs, "index.html") : abs;
    const body = await readFile(file);
    res.writeHead(200, { "Content-Type": MIME[extname(file)] || "application/octet-stream" });
    res.end(body);
  } catch { res.writeHead(404).end("not found"); }
}

// Start the server only when run directly (so the handler can be imported for tests without binding a
// port). Loopback only: this spawns unsandboxed native processes, so it must never be reachable off-host.
if (import.meta.url === `file://${process.argv[1]}`) {
  createServer(handleRequest).listen(PORT, "127.0.0.1", () => {
    console.log(`baseAgent live server on http://localhost:${PORT}/viz/  (native models run LIVE, unsandboxed)`);
  });
}
