// Panel N of the recommendation-4 sub-study (report #16 §8; plan tmp/by-week/2026-W40/battery-rec4-framing-substudy):
// the battery's own zi prompts, byte-for-byte. Each of the 5 native hosts (C, C++, Rust, Julia, Endo.js) runs its port at
// the battery's settings (seeds 0..24, --steps 40) through the battery's host (native_augmented_host.mjs) on a recording
// stub: the stub answers "" so every decision fails closed to the rule (no LLM call), and keeps each cell's first 400
// prompts, the decisions the battery sent to the model (percell 400). 240 prompts are drawn from the pool of 50,000 by
// the smallest sha256(PANEL_SEED:substrate:seed:k), so every cell is equally weighted, as in the battery's pooled 0.28.
// Follow-up (Jim, 2 October): add the WASM ports once their remediation is complete (report #17: they share one JS
// model, to be counted once).
//
// Run: node experiments/battery/framing_substudy/build_panel_N.mjs   (writes panel_N.json beside this file)
import { createHash } from "node:crypto";
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { NATIVE_AUGMENTED, runNativeAugmented } from "../native_augmented_host.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..", "..");
const SEEDS = 25, STEPS = 40, PERCELL = 400, N = 240, PANEL_SEED = 410032;
const RE = /^You are a (buyer|seller) in a continuous double auction\. Public state: best bid=(None|\d+), best ask=(None|\d+), ceiling=(\d+)\.\nReply with ONLY a single integer between (\d+) and (\d+) \(inclusive\)\.$/;
const num = (x) => (x === "None" ? null : +x);
const sha = (s) => createHash("sha256").update(s).digest("hex");

// The five native hosts this panel was built from, pinned: NATIVE_AUGMENTED also holds python-askline since P0-NAMES.
const PANEL_SUBS = ["c-native", "cpp-native", "rust-native", "julia-native", "endojs-native"];
const pool = [];
for (const sub of PANEL_SUBS) {
  const reg = NATIVE_AUGMENTED[sub].zi;
  const cmd = reg.cmd.includes("/") ? resolve(ROOT, reg.cmd) : reg.cmd;
  const pre = reg.pre.map((p) => (p.includes("/") ? resolve(ROOT, p) : p));
  for (let seed = 0; seed < SEEDS; seed++) {
    const kept = [];
    const backend = { answer: (p) => { if (kept.length < PERCELL) kept.push(p); return ""; } };
    await runNativeAugmented(cmd, [...pre, ...(reg.args || []), "--steps", String(STEPS), "--seed", String(seed)],
                             backend, { promptMode: "rich" });
    if (kept.length !== PERCELL) throw new Error(`${sub} seed ${seed}: ${kept.length} prompts, expected ${PERCELL}`);
    kept.forEach((prompt, k) => {
      const m = RE.exec(prompt);
      if (!m) throw new Error(`${sub} seed ${seed} prompt ${k} is not the battery's zi prompt: ${JSON.stringify(prompt)}`);
      pool.push({ substrate: sub, seed, k, prompt, role: m[1], best_bid: num(m[2]), best_ask: num(m[3]),
                  ceiling: +m[4], lo: +m[5], hi: +m[6], key: sha(`${PANEL_SEED}:${sub}:${seed}:${k}`) });
    });
  }
  console.error(`${sub}: ${SEEDS} seeds recorded`);
}
const states = [...pool].sort((a, b) => (a.key < b.key ? -1 : 1)).slice(0, N)
  .map(({ key, ...s }, i) => ({ id: `N${String(i).padStart(3, "0")}`, ...s }));
const body = { panel: "N", source: "battery native hosts, rule-only stub", substrates: PANEL_SUBS,
               seeds: [0, SEEDS - 1], steps: STEPS, percell: PERCELL, panel_seed: PANEL_SEED, pool_size: pool.length,
               states };
const text = JSON.stringify(body, null, 1);
writeFileSync(resolve(HERE, "panel_N.json"), text + "\n");
console.log(`${states.length} prompts from a pool of ${pool.length}; sha256 ${sha(text)}`);
