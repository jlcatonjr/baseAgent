// wasm/endojs-inguest/run-common.mjs — run(args) for the Endo.js in-guest components (export run of world
// model-guest). args are the native CLI args of ports/endojs/augmented.mjs ("--seam S --steps N --seed s");
// "--no-ask" disarms the seam (the deterministic run: no get-decider, no ask), otherwise the seam is armed (the
// native entry's --augmented). The model is built INSIDE run() (Wizer snapshots top-level state). Returns the
// native END line without its newline; a thrown error becomes the err payload.
//
// SINGLE-USE: one run() per instance (as wasm/inguest/common/decider_transport.c and wasm/rust-inguest/src/lib.rs):
// a second call returns err "single-use instance" without running; the host instantiates a fresh component per run
// (inguest_cell.mjs runInGuestCell does). Here the model is built inside run(); single-use is the uniform rule across
// the in-guest components, so no host may rely on re-running any of them.
// No current agent / untypeable ask: see seam.mjs (header). noAgentAsks -> stderr diagnostic, END unchanged;
// untyped -> err.
import * as seam from "./seam.mjs";

// Same parsing as ports/endojs/augmented.mjs: flag(k, d) = argv[indexOf("--"+k) + 1] ?? d.
export function makeRun(seamName, body) {
  let used = false;
  return function run(args) {
    if (used) throw "guest: single-use instance (run() already called; instantiate a fresh component)";
    used = true;
    const argv = Array.from(args || []);
    const flag = (k, d) => { const i = argv.indexOf("--" + k); return i > -1 ? argv[i + 1] : d; };
    const s = flag("seam", seamName);
    if (s !== seamName) throw `this component runs seam '${seamName}', not '${s}'`;
    const seed = +flag("seed", 42);
    const steps = +flag("steps", 40);
    seam.endRun();
    seam.set(!argv.includes("--no-ask"));
    try {
      const end = body({ seed, steps });
      const { noAgentAsks, untyped } = seam.stats;
      if (noAgentAsks) {
        // Diagnostic only. Under `-d all` StarlingMonkey has no stdio import, so where this text lands is the
        // engine's business; the count is not part of the run's result (END unchanged), as in C/Rust.
        try { console.error(`guest: ${noAgentAsks} unattributed ask(s) (noAgentAsks: no current agent) answered by the rule`); } catch { /* no console */ }
      }
      if (untyped) throw `guest: ${untyped} ASK line(s) had no typed form`;
      return end;
    } finally {
      seam.set(false);
      seam.endRun();
    }
  };
}

export const fin = (v) => (Number.isFinite(v) ? v : 0);   // non-finite (zero-trade mean) -> 0, as the native entry
