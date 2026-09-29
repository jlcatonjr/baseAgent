// wasm/experiments/cda-stats.mjs — the JS side of the P5 Python<->JS side-by-side (P5 plan step 6).
//
// Runs the `cda` host world (wasm/demo/model-hosts.mjs) on a shared schedule fixture with the REAL Endo.js
// actuator (wasm/endojs/guest.mjs makeGuest, as baseline-battery.mjs does) and prints one JSON document with,
// per seed, the mean per-period efficiency and the mean transaction price over the first `--periods` periods.
// experiments/harness/wasm_cda_side_by_side.py runs the Python side and combines the two.
//
//   node wasm/experiments/cda-stats.mjs --fixture experiments/harness/fixtures/cda_symmetric_schedule.json \
//        --strategy ZIP --seeds 30 --periods 10
import { readFileSync } from "node:fs";
import { createWorld } from "../demo/model-hosts.mjs";
import { makeGuest } from "../endojs/guest.mjs";

const flag = (k, d) => { const i = process.argv.indexOf("--" + k); return i > -1 ? process.argv[i + 1] : d; };
const fx = JSON.parse(readFileSync(flag("fixture", "experiments/harness/fixtures/cda_symmetric_schedule.json"), "utf8"));
if (fx.institution !== "harness") throw new Error("cda-stats: only the harness institution is mirrored in the cda world");
const STRATEGY = flag("strategy", "ZI-C"), SEEDS = +flag("seeds", 30), PERIODS = +flag("periods", 10);
const RECORDS = process.argv.includes("--records");
const mean = (xs) => (xs.length ? xs.reduce((p, q) => p + q, 0) / xs.length : null);

const perSeed = [];
for (let seed = 0; seed < SEEDS; seed++) {
  const world = createWorld("cda", { seed, strategy: STRATEGY, values: fx.values, costs: fx.costs,
    ceiling: fx.ceiling, quiescence: fx.quiescence, maxTicks: fx.max_ticks });
  const guest = makeGuest(world.imports);
  const limit = PERIODS * fx.max_ticks;                 // a period never exceeds max_ticks ticks
  for (let t = 0; t < limit && world.records().length < PERIODS; t++) world.tick(() => guest.step());
  const recs = world.records().slice(0, PERIODS);
  if (recs.length < PERIODS) throw new Error(`seed ${seed}: only ${recs.length} periods completed`);
  if (world.rejectedPosts() !== 0) throw new Error(`seed ${seed}: the host refused ${world.rejectedPosts()} posts`);
  const prices = recs.flatMap((r) => r.prices);
  perSeed.push({ seed, efficiency: mean(recs.map((r) => r.efficiency)), mean_price: mean(prices),
    trades: prices.length, asks: world.ctx.backendCalls,
    // --records: the full per-period records, for the draw-level parity check (wasm_cda_draw_parity.py)
    ...(RECORDS ? { records: recs.map((r) => ({ period: r.period, prices: r.prices, efficiency: r.efficiency, stop: r.stop, ticks: r.ticks })) } : {}) });
}
console.log(JSON.stringify({ side: "js", engine: "wasm/demo/model-hosts.mjs cda world + wasm/endojs/guest.mjs makeGuest (node)",
  strategy: STRATEGY, periods: PERIODS, per_seed: perSeed }));
