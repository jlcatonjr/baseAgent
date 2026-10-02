# Pre-registration addendum 1: Panel N's WebAssembly follow-up

**Date:** 2026-10-02 (about 18:30 EDT) · **Parent:** `PREREGISTRATION.md` (frozen in `da997ba`; results sealed).
**Decided by:** Jim, 2 October:
- Panel N was built from the 5 native hosts, with the WebAssembly ports to follow once their remediation was
  complete. It is complete: `P0-CERT` was done at about 14:28, and the full seeds 0–9 run followed at 16:06
  (`a5a9792`).
- With the certificate in hand, Jim chose "Add JS world + confirm builds".

## Disclosure: written after Panel N's result was known

This addendum was written after the analysts (Jim and Claude) had seen Panel N's sealed result: RU on Panel N was
"consistent" with 0.28 (0.229). Kevin's side has not seen it. So:
- **Panel N's verdict stays primary.**
- **The battery-weighted figure is secondary.** It includes Panel N's own rate, so it is not an independent second
  test.
- **The rule for a disagreement**, set now: if R is "not reproduced" while Panel N alone was "consistent", the report
  states both verdicts side by side and reads the gap as the JavaScript model's states (Panel J). Neither verdict
  overrides the other, and the band is not moved.

## Why the follow-up changed shape

The certification gate (G-STD v2) requires every in-guest build to emit its native port's prompts byte for byte. So
a Panel N built from the certified builds would repeat Panel N.

The battery's 0.28, the figure the reproduction anchors on, pooled 11 substrates equally (25 seeds × 400 llama calls
each). Six of the 11 were WebAssembly cells, and per report #17 all six ran one shared JavaScript model
(`wasm/demo/model-hosts.mjs`, now the `*-wasm-actuator` substrates). Its zi decision states differ from the ports'
(report #17 recommendation 7; report #16 Appendix C). Panel N covered only the 5 native hosts, which is 5/11 of the
battery's mix. The follow-up adds the other 6/11.

A probe on seed 0 confirmed the facts this addendum relies on:
- **The JavaScript model:** the six actuators give byte-identical zi prompts, and they use the battery's template.
- **The in-guest builds:** each of the seven gives exactly its native counterpart's first 400 prompts.

## Part 1: Panel J, the shared JavaScript model's prompts (stub-only, no calls)

- **Built by:** `build_panel_J.mjs`.
- **Settings:** the battery's own, through its own driver (`wasm_cell.mjs` `runWasmCell` for the five string-ABI
  actuators; `julia_wasm_host.mjs` for the Julia one). Seeds 0–24, `--ticks 40`, the first 400 prompts per cell, on a
  recording stub that answers "" (the rule decides).
- **Identity is required:** the builder must find all six actuators byte-identical per seed, or it stops.
- **The draw:** 240 prompts from the pool of one actuator's sequence (10,000 prompts), by the smallest
  sha256(`410033:js-world:seed:k`). This is the same rule as Panel N, with its own seed.

**The same limitation as Panel N:**
- **Panel J's states come from a stub** that always answers "", so the rule makes every decision.
- **In the battery, llama's usable replies (about 28%) moved the order book**, so the battery's states were partly
  LLM-shaped.
- **So Panel J approximates** the battery's JavaScript-model states, as Panel N approximates its native ones.

## Part 2: the in-guest confirmation check (stub-only, no calls; not sealed)

- **Built by:** `confirm_inguest_prompts.mjs`.
- **Settings:** seeds 0–24, `--steps 40`, the first 400 prompts per cell, on the same recording stub.
- **The check:** each in-guest zi build must reproduce its native counterpart's prompt sequence byte for byte:
  - `c-wasm-inguest` vs `c-native`;
  - `cpp-wasm-inguest` vs `cpp-native`;
  - `rust-wasm-inguest` vs `rust-native`;
  - `julia-wasm-inguest` vs `julia-native`;
  - `python-wasm-inguest` vs `python-askline`;
  - `js-guest` and `endojs-guest` vs `endojs-native`.
- **The verdict:** PASS if all 175 cells (7 × 25) match; otherwise FAIL, with the first differing prompt.
- **What a pass means:** the certified builds add nothing to Panel N. A fail is reported and does not block Part 3.

## Part 3: the reproduction arms on Panel J (paid; sealed)

- **Built by:** `run_addendum1.mjs`, using `run.mjs`'s request builders.
- **The arms:**
  - **RU-J:** the battery's exact request (`chatBody`, cap 8, T=0, provider not pinned);
  - **RP-J:** the same plus the provider pin, nothing else.
- **Scale:** 2 × 240 = **480 calls**, under a cap of $0.50. Expected cost about $0.01.
- **Results** go to `sealed/addendum1/`, sealed on the same terms as report #18. They are released when llama's
  Experiment 1 screens are recorded, or sooner at Kevin's request.

## Analysis (frozen before any paid call; description)

`analyze_addendum1.py` reuses `analyze_framing.py`'s classifier output format and statistics. It reports:

1. **Per arm:** the usable rate with a 95% Clopper-Pearson interval, and the class shares (`arms.mjs` `classify`).
2. **The provider contrast** RU-J − RP-J (exact McNemar, paired on Panel J).
3. **The battery-weighted reproduction:** `R = (5/11) · rate(RU on Panel N) + (6/11) · rate(RU-J on Panel J)`.
   - The same weights apply to RP.
   - Panel N's RU and RP rates are read from the sealed `analysis.json`.
   - The verdict uses the original band, 0.18–0.38: "consistent" or "not reproduced".
   - The weighting mirrors the battery's equal weighting of its 11 substrates. Checked: `battery_significance.py`
     pools by calls, and every llama zi cell has 400 calls across all 11 × 25 cells, which reproduces 0.2796.
   - An approximate 95% interval comes from the delta method over the two independent panels:
     `R ± 1.96 · sqrt(w1² · p1(1−p1)/n1 + w2² · p2(1−p2)/n2)`.
4. **The JavaScript model against the native hosts:** RU-J against RU on Panel N, unpaired (rates and intervals
   only). The two panels hold different states.

No other contrast is planned. Anything else is labelled post-hoc.

**Counting:** an infrastructure failure counts only for a state that never got a reply. A failure followed by a
successful retry on resume is not counted.

**Provenance:** these files are committed, and their hashes frozen in `ANALYSIS_FROZEN_ADDENDUM1.json`, before the
first paid call. The run records its git head and these hashes.

## Deviations already known

- **`build_panel_N.mjs` was edited after the run** by the WASM session (`P0-NAMES` added `python-askline` to the
  host table). The edit pins the panel's 5 native hosts in their original order. It preserves behaviour, but it
  changes the hash `ANALYSIS_FROZEN.json` records. Report #18 will note it.
