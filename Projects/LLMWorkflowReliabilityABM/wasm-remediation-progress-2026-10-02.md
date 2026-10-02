# WASM remediation: progress at 2026-10-02, 19:16 EDT

**Project:** LLMWorkflowReliabilityABM / baseAgent `wasm/`, `ports/` · **Snapshot:** 2026-10-02, 19:16 EDT
**Sources:**
- the programme's tracking table, `tmp/by-week/2026-W40/wasm-in-guest-models.pairs.csv`;
- git history (commits cited);
- report #17 §10 (status and trajectory) and §11 (confinement statement).

**Background:** report #17 found that the battery's six WebAssembly substrates all ran one shared JavaScript model on
the host. The remediation compiles each language's own models into WebAssembly components ("in-guest") and certifies
each against its native port.

**The certification gate.** It requires an exact match against that language's native port, on stub backends with no
paid calls. It checks:
- the END line, the ask count and the option-count histogram;
- the ASK-line and prompt hashes;
- the accepted and fallback counts;
- parity with the deterministic mode;
- provenance and the import surface.

## Models running inside WebAssembly

There are 18 language × model pairs. dga is deferred, for cost.

| Language | Schelling | Sugarscape | zi | Certified (clean worktree, seeds 0–9) | Imports besides the decision call |
|---|---|---|---|---|---|
| C | ✅ | ✅ | ✅ | 90/90, parity 30/30 | 14 WASI interfaces, no sockets (filesystem denied by the host) |
| C++ | ✅ | ✅ | ✅ | 90/90, parity 30/30 | as C |
| Rust | ✅ | ✅ | ✅ | 90/90, parity 30/30 | 11 WASI interfaces |
| Python (embedded CPython) | ✅ | ✅ | ✅ | 120/120, parity 40/40 | 25 WASI interfaces, sockets included, all denied by host policy; none was called |
| Endo.js, plain (js-guest) | ✅ | ✅ | ✅ | 90/90, parity 30/30 | none |
| Endo.js, SES (endojs-guest) | ✅ | ✅ | ✅ | 90/90, parity 30/30; SES holds 69/69 | none |
| Julia (allocation-free subset port) | ✅ | ✅ | ✅ | 90/90, parity 30/30 | 8 WASI interfaces |
| **Total** | **6/6** | **6/6** | **6/6** | **18/18 pairs** | |

The certification is `a5a9792` (the full G-STD v2 run on seeds 0–9, at `95c3071`). The import surfaces are from report
#17 §11.1.

## Programme items

| Item | Status | Evidence or note |
|---|---|---|
| Command modules (C, C++, Rust compiled to plain WebAssembly programs) | ✅ done | 90/90 under node and under the `wasmtime` sandbox |
| Contract, host, hardening, WASI allow-lists, deny probe | ✅ done | deny probe 10/10 |
| Endo.js SES spike; Julia feasibility spike | ✅ done | SES holds within its stated scope; Julia via a subset port |
| Full certification (`P0-CERT`) | ✅ done | `a5a9792`; evidence regenerated at `95c3071` |
| Substrate renames (`P0-NAMES`) | ✅ done | `36442de`; the old keys are kept as aliases |
| Confinement statement (`P0-CONFINE-DOC`) | ✅ done | report #17 §11; CapabilityArchitecture doc 19 on per-agent confinement (`ef7376c`) |
| Report #16 re-analysis (`P0-R16-REANALYSIS`) | ✅ done | `c184916`; report #16 Appendix C |
| Hostile probes inside the components | ✅ done | C, C++, Rust and Python; a static check for Julia |
| Security fixes F1 (host environment and stdout exposed to guests) and F2 | ✅ fixed | `36442de`, `3355135` |
| Retire the shared JavaScript model (`P0-RETIRE-JSWORLD`) | ⏳ pending | |
| Security clearance (`P0-SEC`) | ⏳ pending | must precede any paid in-guest run |
| Paid re-run (`P0-PAID-PLAN`) | ⏳ pending | about $110 approved for the first certified wave; the full run is about $310–325, an estimate; awaits the operator's budget decision |
| Rule-only cross-port check (`P0-RECERT`) | ⏸ deferred | deferred with dga |
| dga (6 pairs, its configuration pin, the Python dga seam) | ⏸ deferred | cost decision |

## Report #18's Panel N follow-up

| Part | Status |
|---|---|
| In-guest prompts match their native ports | ✅ PASS, 175/175 cells (`experiments/battery/framing_substudy/confirm_inguest_prompts.json`) |
| Panel J (the shared JavaScript model's prompts) | ✅ built; all six actuators identical on 25 seeds |
| Reproduction arms on Panel J | ✅ run (480 calls, $0.0007); results sealed with report #18 |

## Overall

Every planned build exists and is certified, and the confinement and re-analysis work is done. Three items stand
before paid runs on the new builds:
- retiring the shared JavaScript model;
- the security clearance;
- the operator's budget decision for the paid re-run.

**Two caveats travel with the certificate** (report #17 §10):
- An exact match cannot detect a bug that a build and its native port share.
- Some component binaries are not bit-reproducible across checkouts, so a paid run must use builds made and certified
  in the same clean checkout.
