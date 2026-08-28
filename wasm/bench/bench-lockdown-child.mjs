// wasm/bench/bench-lockdown-child.mjs — measures the Endo.js framework running under a REAL SES
// realm (no wasm): `lockdown()` freezes the shared intrinsics and installs `harden`, so the model's
// capabilities become genuinely tamper-proof ocap handles (the confined tier, in-realm). Because
// `lockdown()` is irreversible and process-global, this runs in its OWN process — bench.mjs spawns it
// and folds the one JSON result into the table. It uses the SAME model/params as bench.mjs's plain
// framework row, so the delta between the two rows is exactly the cost of the SES boundary.
//
// Output (stdout, last line): {"nsPerStep":..,"agents":..,"ses":true}
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../..");
const GRID = 30, THRESHOLD = 0.7, SEED = 42, TICKS = 300, WARMUP = 40, REPS = 7;
const median = (a) => { const s = [...a].sort((x, y) => x - y), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };

// Resolve `ses` from wasm/endojs (where it is installed) regardless of this file's location, then
// lock down with the SAME options the project uses (wasm/endojs/entry.mjs, ports/endojs/harden.mjs).
const require = createRequire(import.meta.url);
const sesEntry = require.resolve("ses", { paths: [resolve(REPO, "wasm/endojs")] });
await import(pathToFileURL(sesEntry).href);
lockdown({ errorTaming: "unsafe", stackFiltering: "verbose", overrideTaming: "severe" });

// Import the framework AFTER lockdown so maybeHarden (read at call time) hardens for real.
const { SchellingModel } = await import(pathToFileURL(resolve(REPO, "ports/endojs/models/schelling.mjs")).href);
const { sesActive } = await import(pathToFileURL(resolve(REPO, "ports/endojs/core/harden.mjs")).href);
if (!sesActive()) { console.log(JSON.stringify({ error: "lockdown did not activate (harden absent)" })); process.exit(1); }

const times = []; let agents = 0;
for (let r = 0; r < REPS; r++) {
  const m = new SchellingModel({ width: GRID, height: GRID, threshold: THRESHOLD, seed: SEED }); m.recordBaseline();
  agents = m.agents.length;
  for (let t = 0; t < WARMUP; t++) m.step();
  const t0 = performance.now();
  for (let t = 0; t < TICKS; t++) m.step();
  times.push(performance.now() - t0);
}
const med = median(times);
console.log(JSON.stringify({ nsPerStep: (med * 1e6) / (agents * TICKS), agents, ticks: TICKS, ms: med, ses: true }));
