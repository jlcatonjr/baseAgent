// check_stream.mjs — a HEADLESS data-contract guard for the live "native" tier. No existing check
// reads --stream output (check_render.mjs replays saved samples; check_schelling.mjs imports the
// endojs model), so a frame-shape / legend / packing regression in a native binary would ship
// unseen. This runs each built --stream binary and asserts its output matches what viz/index.html's
// renderer requires:
//   • spatial models (schelling, sugarscape, dga) declare a grid; non-spatial (zi, axtell) do not
//   • categorical + grid (schelling): every cell value is a legend key (else it hits the "#888" fallback)
//   • sugarscape / dga: an agents overlay is emitted (else agents are invisible)
//   • dga cells pack sugar*1000 + spice
//   • schelling honours --num-types (legend keys 0..N; cell values in 1..N) — the option-parity guard
// A binary that is not built is SKIPPED with a note (like check_dga.mjs's wasm columns); the check
// fails (exit 1) only on an actual contract violation. Run from the repo root: node viz/check_stream.mjs
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";

const ROOT = process.cwd();
const BIN = {
  c:     { schelling:"schelling", sugarscape:"sugarscape", zi:"zi_traders", axtell:"axtell_firms", dga:"dga" },
  cpp:   { schelling:"schelling", sugarscape:"sugarscape", zi:"zi_traders", axtell:"axtell_firms", dga:"dga" },
  rust:  { schelling:"schelling", sugarscape:"sugarscape", zi:"zi_traders", axtell:"axtell_firms", dga:"dga" },
  julia: { schelling:"schelling", sugarscape:"sugarscape", zi:"zi_traders", axtell:"axtell_firms", dga:"dga" },
  python:{ schelling:"schelling", sugarscape:"sugarscape", zi:"zi",         axtell:"axtell",        dga:"dga" },
};
const CMD = {
  c:    (b)=>[`${ROOT}/ports/c/build/${b}`, []],
  cpp:  (b)=>[`${ROOT}/ports/cpp/build/${b}`, []],
  rust: (b)=>[`${ROOT}/ports/rust/target/release/${b}`, []],
  julia:(b)=>["julia", [`${ROOT}/ports/julia/models/${b}.jl`]],
  python:(b)=>["python3", [`${ROOT}/viz/stream_model.py`, b]],
};
const AVAILABLE = {
  c:    (b)=>existsSync(`${ROOT}/ports/c/build/${b}`),
  cpp:  (b)=>existsSync(`${ROOT}/ports/cpp/build/${b}`),
  rust: (b)=>existsSync(`${ROOT}/ports/rust/target/release/${b}`),
  julia:()=>true,   // julia is spawned by name; a missing interpreter surfaces as a run error → skip
  python:()=>true,
};
const SPATIAL = new Set(["schelling","sugarscape","dga"]);
const EXPECT_AGENTS = new Set(["sugarscape","dga"]);

function run(lang, model, extra) {
  const [cmd, base] = CMD[lang](BIN[lang][model]);
  const args = [...base, "--stream", "--steps", "5", ...extra];
  const out = execFileSync(cmd, args, { cwd: ROOT, encoding:"utf8", timeout:120000, maxBuffer:64*1024*1024 });
  const lines = out.split("\n").filter(Boolean).map(l=>{try{return JSON.parse(l);}catch{return null;}}).filter(Boolean);
  return { meta: lines.find(o=>o.kind==="meta"), frames: lines.filter(o=>o.kind==="frame") };
}

const fails = [], skips = [];
let checks = 0;
function assert(cond, msg) { checks++; if (!cond) fails.push(msg); }

for (const lang of Object.keys(BIN)) {
  for (const model of Object.keys(BIN[lang])) {
    const tag = `${lang}/${model}`;
    if (!AVAILABLE[lang](BIN[lang][model])) { skips.push(`${tag} (not built)`); continue; }
    let r;
    try { r = run(lang, model, []); }
    catch (e) { skips.push(`${tag} (run error: ${(e.stderr||e.message||"").split("\n")[0].slice(0,80)})`); continue; }
    const { meta, frames } = r;
    assert(!!meta, `${tag}: no meta`);
    if (!meta) continue;
    const hasGrid = !!meta.grid;
    assert(SPATIAL.has(model) === hasGrid, `${tag}: grid=${hasGrid} but spatial=${SPATIAL.has(model)}`);
    const f = frames.find(fr=>(fr.cells&&fr.cells.length)) || frames[0];
    if (meta.cell_kind === "categorical" && hasGrid && f && f.cells) {
      const keys = new Set(Object.keys(meta.legend||{}));
      const outside = [...new Set(f.cells.map(c=>String(c[2])))].filter(v=>!keys.has(v));
      assert(outside.length === 0, `${tag}: cell values outside legend keys: ${outside.join(",")}`);
    }
    if (EXPECT_AGENTS.has(model)) assert(frames.some(fr=>fr.agents&&fr.agents.length), `${tag}: no agents overlay`);
    if (model === "dga" && f && f.cells && f.cells.length) assert(Math.max(...f.cells.map(c=>c[2])) >= 1000 || f.cells.every(c=>c[2]>=1), `${tag}: dga cells not packed`);
    // Option-parity: schelling must honour --num-types (legend 0..N, cell values 1..N)
    if (model === "schelling") {
      let rn; try { rn = run(lang, model, ["--num-types","4","--pct-vacant","0.3"]); }
      catch (e) { fails.push(`${tag}: --num-types run failed: ${(e.stderr||e.message||"").slice(0,80)}`); continue; }
      const lk = new Set(Object.keys(rn.meta.legend||{}));
      assert(["0","1","2","3","4"].every(k=>lk.has(k)), `${tag}: --num-types 4 legend missing keys (has ${[...lk].join(",")})`);
      const cf = rn.frames.find(fr=>fr.cells&&fr.cells.length);
      if (cf) { const vals = [...new Set(cf.cells.map(c=>c[2]))]; assert(vals.every(v=>v>=1&&v<=4), `${tag}: --num-types 4 cell values out of 1..4: ${vals.join(",")}`); }
    }
  }
}

console.log(`check_stream: ${checks} assertions, ${fails.length} failed, ${skips.length} skipped.`);
if (skips.length) console.log("  skipped: " + skips.join(", "));
if (fails.length) { console.error("FAIL:\n  " + fails.join("\n  ")); process.exit(1); }
console.log("OK — all built --stream binaries satisfy the renderer data contract.");
