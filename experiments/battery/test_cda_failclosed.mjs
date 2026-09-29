// test_cda_failclosed.mjs — OFFLINE fail-closed test for the P5 `cda` seam (zero spend, no key, no network).
//
// Pattern: test_failclosed.mjs. Drives the cda world through the SAME runner paid_cell.mjs uses
// (wasm_cell.mjs runWasmCell) with STUB backends — never openrouter_backend.mjs, which reads the key at import.
// Asserts: (1) every stub (empty, throwing, garbage, out-of-range) degrades each quote to the strategy's own
// rule — the cell completes, no quote is accepted, one fallback per call, and the trajectory equals the
// no-backend run; (2) a valid in-range stub drives the actuation (accepted == calls, and the host books what
// the LLM chose); (3) a stub that stops answering after N calls (per-cell cap exhaustion) degrades after N;
// (4) the call world has no LLM seam; (5) the host refuses out-of-range / unsolicited posts (a hostile guest
// cannot bid above its value). Runs with the Endo.js makeGuest source always, and with every rebuilt
// component that is present locally (C, C++, Rust, Endo.js). Run: node experiments/battery/test_cda_failclosed.mjs
import { existsSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { runWasmCell } from "./wasm_cell.mjs";
import { createWorld } from "../../wasm/demo/model-hosts.mjs";
import { makeGuest } from "../../wasm/endojs/guest.mjs";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log("  ok   " + m); } else { fail++; console.log("  FAIL " + m); } };

const TICKS = 3, SEED = 5;
const range = (prompt) => { const m = /between (\d+) and (\d+)/.exec(prompt); return m ? [+m[1], +m[2]] : null; };
const stubs = {
  empty: { answer: () => "" },
  throwing: { answer: () => { throw new Error("boom"); } },
  garbage: { answer: () => "I would bid about a hundred" },
  outOfRange: { answer: () => "999999" },
};
const guests = [["makeGuest", { instantiate: (imports) => makeGuest(imports) }]];
for (const [name, dir] of [["ccpp", "wasm/wasm-artifacts/ccpp-augmented-transpiled"], ["cxx", "wasm/wasm-artifacts/cxx-augmented-transpiled"],
  ["rust", "wasm/wasm-artifacts/rust-augmented-transpiled"], ["endojs-wasm", "wasm/wasm-artifacts/endojs-augmented-transpiled"]]) {
  if (existsSync(resolve(ROOT, dir))) guests.push([name, { dir }]); else console.log(`  skip ${name} — artifact absent`);
}

const run = (g, backend, extra = {}) => runWasmCell({ ...g, seam: "cda", seed: SEED, ticks: TICKS, backend,
  worldOpts: { strategy: "mix", ...extra } });
const trajectory = (world) => JSON.stringify({ r: world.records(), p: world.allPrices() });

for (const [gname, g] of guests) {
  const base = await run(g, undefined);
  const baseT = trajectory(base.world);
  ok(base.world.ctx.llmCalls === undefined, `${gname}: no backend -> no LLM calls`);

  // 1. every failing stub degrades to the rule, byte-identically
  for (const [sname, stub] of Object.entries(stubs)) {
    let r, crashed = null;
    try { r = await run(g, stub); } catch (e) { crashed = String(e).slice(0, 60); }
    ok(!crashed, `${gname}/${sname}: cell completes${crashed ? " (" + crashed + ")" : ""}`);
    if (crashed) continue;
    const c = r.world.ctx;
    ok(c.llmCalls > 0 && (c.llmAccepted || 0) === 0 && c.fallbacks === c.llmCalls,
       `${gname}/${sname}: ${c.llmCalls} calls, 0 accepted, ${c.fallbacks} fallbacks`);
    ok(trajectory(r.world) === baseT, `${gname}/${sname}: trajectory == the no-backend rule run`);
    ok(r.world.rejectedPosts() === 0, `${gname}/${sname}: host refused no post`);
  }

  // 2. a valid stub drives actuation: each trader posts the LOW end of its no-loss range (buyers bid 1, sellers
  //    ask their cost) -> no bid ever reaches an ask, so no trade can occur, unlike the rule run.
  {
    const r = await run(g, { answer: (p) => String(range(p)[0]) });
    const c = r.world.ctx;
    ok(c.llmCalls > 0 && c.llmAccepted === c.llmCalls && !c.fallbacks, `${gname}/valid: accepted == calls (${c.llmCalls})`);
    ok(r.world.allPrices().length === 0 && base.world.allPrices().length > 0,
       `${gname}/valid: the LLM's quotes are what the host booked (0 trades vs ${base.world.allPrices().length} under the rule)`);
  }

  // 3. per-cell cap exhaustion: answers the first 5 calls, then "" (what the real ledger returns once capped)
  {
    let n = 0;
    const r = await run(g, { answer: (p) => (n++ < 5 ? String(range(p)[0]) : "") });
    const c = r.world.ctx;
    ok(c.llmAccepted === 5 && c.fallbacks === c.llmCalls - 5, `${gname}/cap: 5 accepted, then ${c.fallbacks} fallbacks`);
  }
}

// 4. the call world has no LLM seam (P4 refuses LLM traders in the call market)
{
  const w = createWorld("call", { seed: 1, backend: { answer: () => { throw new Error("must not be called"); } } });
  const g = makeGuest(w.imports);
  for (let t = 0; t < 3; t++) w.tick(() => g.step());
  ok(w.ctx.llmCalls === undefined && w.records().length === 3, "call: backend never consulted; 3 periods cleared");
}

// 5. the host refuses out-of-range and unsolicited posts (POLA: the no-loss range is host-enforced)
{
  const w = createWorld("cda", { seed: 1 });
  const h = w.imports["baseagent:abm/market"].getHandle();
  w.ctx.cur = 0;                                         // buyer 0 (value 200), not asked yet
  h.postBid(150);                                        // unsolicited: no ask preceded it
  const act = w.imports["baseagent:abm/model-access"].getModel().ask("act 0 0");
  const buyer19 = 19;                                    // buyer 19 has value 10
  w.ctx.cur = buyer19; w.imports["baseagent:abm/model-access"].getModel().ask("act 0 0");
  h.postBid(11);                                         // above its value: refused
  ok(/^b \d+$/.test(act) && w.rejectedPosts() === 2 && w.snapshot().scalars.period === 0,
     "cda host refuses an unsolicited post and a bid above the trader's value");
}

console.log(`\nCDA FAIL-CLOSED: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
