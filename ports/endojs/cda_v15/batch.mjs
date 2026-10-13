// batch.mjs — the Endo.js port's batch program for the v15 conformance protocol (conformance/PROTOCOL.md).
//
//   node ports/endojs/cda_v15/batch.mjs [--require-ses | --no-ses]  < jobs
//
// Input: first line the recorded code identity (canonical JSON text); then one run per line,
// `world arm Q seed grid_step`. Output: `<canonical_sha> <recorded_sha> <n_events>` per run, in input order.
// Errors: a line `ERROR ...` and a non-zero exit.
//
// SES. Before the market modules load, this entry tries to lock the realm down with SES: `import("ses")` (resolved
// the usual Node way, from this file's directory upward), or the module path in the environment variable
// BASEAGENT_SES when that is set. When SES is found it calls lockdown(), so every capability the market mints
// (`maybeHarden`) is hardened for real and the shared intrinsics are frozen; when it is not found the port runs on
// plain Node with the same code (the identity `maybeHarden`). The mode goes to stderr, never to stdout; the outputs
// are identical in both modes. `--require-ses` fails when SES is absent; `--no-ses` skips it.

import { createInterface } from "node:readline";
import { pathToFileURL } from "node:url";

const args = process.argv.slice(2);
const requireSes = args.includes("--require-ses");
const noSes = args.includes("--no-ses");

async function trySes() {
  if (noSes) return "plain node (--no-ses)";
  const candidates = [];
  if (process.env.BASEAGENT_SES) candidates.push(pathToFileURL(process.env.BASEAGENT_SES).href);
  candidates.push("ses");
  for (const spec of candidates) {
    try {
      await import(spec);
      // eslint-disable-next-line no-undef
      lockdown({ errorTaming: "unsafe", stackFiltering: "verbose", overrideTaming: "severe" });
      return `SES lockdown (${spec === "ses" ? "ses" : process.env.BASEAGENT_SES})`;
    } catch (err) {
      if (typeof globalThis.lockdown === "function" && !/not found|Cannot find/i.test(String(err))) throw err;
    }
  }
  return null;
}

let mode;
try {
  mode = await trySes();
} catch (err) {
  process.stdout.write(`ERROR SES lockdown failed: ${err && err.message}\n`);
  process.exit(2);
}
if (mode === null) {
  if (requireSes) {
    process.stdout.write("ERROR --require-ses: the ses package was not found (set BASEAGENT_SES or install ses)\n");
    process.exit(2);
  }
  mode = "plain node (ses not found; maybeHarden is the identity)";
}
process.stderr.write(`[endojs cda_v15] ${mode}\n`);

const { run, hashes } = await import("./v15.mjs");

const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
let code = null;
let lineNo = 0;
try {
  for await (const raw of rl) {
    lineNo++;
    const line = raw.replace(/\r$/, "");
    if (code === null) {
      code = line;
      continue;
    }
    if (!line.trim()) continue;
    const parts = line.split(" ");
    if (parts.length !== 5) throw new Error(`line ${lineNo}: expected 'world arm Q seed grid_step', got ${JSON.stringify(line)}`);
    const [world, arm, qText, seedText, gText] = parts;
    if (!/^-?\d+$/.test(seedText) || !/^\d+$/.test(gText) || !(qText === "none" || /^\d+$/.test(qText))) {
      throw new Error(`line ${lineNo}: malformed run ${JSON.stringify(line)}`);
    }
    const Q = qText === "none" ? null : Number(qText);
    const ev = run(world, arm, Q, seedText, Number(gText));
    const h = hashes(ev, code);
    process.stdout.write(`${h.canonical} ${h.recorded} ${h.n}\n`);
  }
  if (code === null) throw new Error("empty input: the first line must be the recorded code identity");
} catch (err) {
  process.stdout.write(`ERROR ${err && err.message ? err.message : String(err)}\n`);
  process.exitCode = 1;
}
