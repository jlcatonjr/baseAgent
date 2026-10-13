// batch.mjs — the Endo.js port's batch program for the v15 conformance protocol (conformance/PROTOCOL.md).
//
//   node ports/endojs/cda_v15/batch.mjs --no-ses  < jobs                       (plain Node)
//   BASEAGENT_SES=/abs/path/to/ses node ports/endojs/cda_v15/batch.mjs --ses  < jobs   (SES lockdown)
//
// Input: first line the recorded code identity (canonical JSON text); then one run per line,
// `world arm Q seed grid_step`. Output: `<canonical_sha> <recorded_sha> <n_events>` per run, in input order.
// Errors: a line `ERROR ...` and a non-zero exit.
//
// SES is explicit, never searched for (no bare `import("ses")`, which would walk every parent directory's
// node_modules and could load an unpinned, unvetted package: CWE-427). With `--ses`, the environment variable
// BASEAGENT_SES must give an ABSOLUTE path to the ses package directory (or its entry file); anything else is
// refused. The entry is loaded from that path only, then lockdown() runs before the market modules load, so
// `maybeHarden` hardens for real. Without `--ses` (the conformance argv passes `--no-ses` explicitly) the port runs
// on plain Node and `maybeHarden` is the identity. The mode, and the ses version when used, go to stderr; the
// outputs are identical in both modes.

import { readFileSync, statSync } from "node:fs";
import { createInterface } from "node:readline";
import { dirname, isAbsolute, join } from "node:path";
import { pathToFileURL } from "node:url";

const args = process.argv.slice(2);
const useSes = args.includes("--ses");
const noSes = args.includes("--no-ses");
const unknown = args.filter((a) => a !== "--ses" && a !== "--no-ses");

function refuse(msg) {
  process.stdout.write(`ERROR ${msg}\n`);
  process.exit(2);
}

if (unknown.length) refuse(`unknown argument(s) ${unknown.join(" ")}; use --ses or --no-ses`);
if (useSes && noSes) refuse("--ses and --no-ses are exclusive");

let mode = "plain node (--no-ses; maybeHarden is the identity)";
if (!noSes && !useSes) mode = "plain node (no --ses given; maybeHarden is the identity)";
if (useSes) {
  const p = process.env.BASEAGENT_SES;
  if (!p) refuse("--ses: BASEAGENT_SES is not set (an absolute path to the ses package is required)");
  if (!isAbsolute(p)) refuse(`--ses: BASEAGENT_SES must be an absolute path, got ${JSON.stringify(p)}`);
  let st;
  try {
    st = statSync(p);
  } catch {
    refuse(`--ses: BASEAGENT_SES path does not exist: ${p}`);
  }
  const pkgDir = st.isDirectory() ? p : dirname(p);
  let pkg;
  try {
    pkg = JSON.parse(readFileSync(join(pkgDir, "package.json"), "utf8"));
  } catch {
    refuse(`--ses: no readable package.json in ${pkgDir}`);
  }
  if (pkg.name !== "ses") refuse(`--ses: ${pkgDir} is package ${JSON.stringify(pkg.name)}, not ses`);
  const entry = st.isDirectory() ? join(p, "index.js") : p;
  try {
    await import(pathToFileURL(entry).href);
    // eslint-disable-next-line no-undef
    lockdown({ errorTaming: "unsafe", stackFiltering: "verbose", overrideTaming: "severe" });
  } catch (err) {
    refuse(`--ses: SES lockdown failed: ${err && err.message}`);
  }
  mode = `SES lockdown (ses ${pkg.version} from ${entry})`;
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
