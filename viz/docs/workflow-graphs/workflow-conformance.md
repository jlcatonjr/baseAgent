# Base-Model Workflow Graphs & Cross-Port Conformance

**Date:** 2026-09-19 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Generator:** `viz/model_workflow_graphs.py`
**Plan:** `tmp/by-week/2026-W38/base-model-workflow-graphs.plan.md`
**Written for:** engineers verifying that every language port runs the same per-tick workflow.

## What this is
A directed **workflow (control-flow) graph** of each of the five **base (no-LLM) models** — the deterministic
per-tick pipeline `perceive → decide-by-rule → act → update`, with decision branches — plus a **cross-port
conformance check** confirming each of the six language ports (Python, C, C++, Rust, Julia, Endo.js) realizes
the same workflow. The graphs are generated **programmatically with fixed coordinates (no auto-layout), so
output bytes are stable**: a double-run byte-diff is byte-identical (verified), and all five SVGs are
well-formed XML. Re-generate with `python3 viz/model_workflow_graphs.py`.

The green **`decide · rule`** node in each graph marks the deterministic decision an LLM would stand in for —
i.e. the workflow the LLM must reproduce (ties this back to the RQ1/RQ2 reliability question).

| Model | Workflow graph | Decision-rule seam (the LLM-replaceable node) |
|---|---|---|
| Schelling | [schelling.svg](schelling.svg) | relocate to a random empty cell (`rng.choice`) |
| Sugarscape (single-good) | [sugarscape.svg](sugarscape.svg) | Rule-M move: max sugar → nearest → tie |
| ZI traders | [zi_traders.svg](zi_traders.svg) | random no-loss quote in budget |
| Axtell firms | [axtell_firms.svg](axtell_firms.svg) | argmax-welfare firm choice + tie-break |
| DGA (Sugarscape+Exchange) | [dga.svg](dga.svg) | Cobb-Douglas welfare move · reservation MRS · GA make_child |

*(SVGs sit in this same directory, `viz/docs/workflow-graphs/`.)*

## Cross-port conformance — verdict

**Four of five models: IDENTICAL workflow across all six ports.** Every workflow stage has a corresponding
symbol in every port (symbol map with `file:line` in the appendix). The per-tick control flow — random
activation → the decision-rule → act → update/metric — matches stage-for-stage.

| Model | py | c | cpp | rust | julia | endojs | verdict |
|---|---|---|---|---|---|---|---|
| Schelling | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | **same workflow** |
| Sugarscape | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | **same workflow** |
| ZI traders | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | **same workflow** |
| Axtell firms | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | **same workflow** |
| DGA | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | **same DAG, divergent breed CONFIG** |

Every port shares the same phase structure for DGA too — regrow → movement sweep → Rule-T market → metabolism/
death → reap → reproduction (distributed GA) → record — with matching per-stage symbols (movement `_choose`/
`dga_move_step`/`move_one`; trade `Market.run`/`market_run`/`trade_pair`; GA `inherit_theta`/`mutate_*` present
in all six). **The divergence is not in the workflow graph; it is in the default breed CONFIGURATION.**

## The DGA divergence — root cause (corrects the earlier theta/gamma guess)
The cross-port equivalence battery (`viz/docs/cross-port-equivalence-battery.md`) found DGA population spanning
847–1819 across languages. This is **not** a theta/gamma semantics bug (θ, γ, δ, mut_rate are present and
inherited in all six ports). It is a **default-breed-composition mismatch across ports and entry points**,
verified directly:

| Port | DGA default `breeds` | source | observed gen-N `basic_share` (battery seed 1) |
|---|---|---|---|
| Python (constructor) | `"optimizer"` | `models/sugarscape.py:57` | 1.00 (stream entry configures the run) |
| C / C++ / Rust / Julia (binary default) | `"evolve"` (GA-determined; `!--basic`) | `ports/c/dga.c:17-20`, `ports/rust/src/bin/dga.rs:39`, `ports/julia/models/dga.jl:37` | C/C++ ~0.72 · Rust ~0.87 · Julia 1.00 |
| Endo.js (constructor) | `"basic"` | `ports/endojs/models/sugarscape_exchange.mjs:480` | (not in the native battery) |

Two compounding facts:
1. **Constructor defaults differ three ways** — `optimizer` (Python) vs `evolve` (native binaries) vs `basic`
   (Endo.js) — so "the DGA" boots a different breed population depending on the port.
2. **The stream/CLI entry points do not feed a uniform breed config**, so the *observed* `basic_share` (Python
   1.00, C/C++ ~0.72, Rust ~0.87, Julia 1.00) does not even match the constructor-default table — itself a
   finding: DGA has no single canonical default breed configuration across the entry points.
3. **A third breed (`Policy`) exists only in Python** (`models/sugarscape_agents.py:758`); Endo.js ships the GA
   scaffolding but instantiates none; C/C++/Rust/Julia have no Policy path. Structure also differs: Python and
   Endo.js use a breed subclass hierarchy; C/C++/Rust/Julia use one tagged struct with a `breed` enum branch.

**Recommendation:** the DGA workflow graph is portable, but DGA is **not cross-port comparable until a single
canonical default breed configuration is fixed across every port and entry point**. Pin `breeds` (and the
Policy-breed availability) identically, then re-run the equivalence battery. This corroborates and localizes
the battery's DGA divergence.

## Audit & revision (2026-09-19)
The graphs were audited for **accuracy** and **readability** and revised:
- **Readability:** the legend previously overlapped the header and the first node (and was off-canvas on
  the single-lane graphs). Fixed — the legend now sits at the **bottom, centred**; the canvas is widened to
  fit the title/subtitle and the legend; content is horizontally centred; per-node **tag chips were removed**
  (colour + the legend convey kind, so nothing overlaps titles); long titles now **wrap**; and each decision
  diamond shows its **branch note** beneath the shape.
- **Accuracy:** each graph was checked against the Python-reference extraction (appendix `file:line`); the
  decision branches and the green decide-rule seam match the source.
- **Self-audit gate:** the generator now runs a deterministic overlap audit on every build (no node overlaps
  another node or the legend; nothing is off-canvas) and prints `READABILITY AUDIT: ALL CLEAN`. Re-verified
  byte-identical across runs; all five SVGs are well-formed XML.

## How the graphs were built (determinism)
`viz/model_workflow_graphs.py` encodes each model's per-tick workflow as an explicit node/edge spec (each node
carries a fixed `(row, lane)`), grounded in the Python reference source (appendix `file:line`). Rendering is
pure-stdlib SVG with hand-placed coordinates — no layout engine, no randomness, no timestamps — so re-runs are
byte-identical (gate: `diff` of two runs is empty; verified 2026-09-19). This mirrors
`Projects/LLMWorkflowReliabilityABM/figures/experiment_graphs.py` (same visual grammar, same determinism
discipline), so the base-model graphs and the experiment graphs read as one family.

## Appendix — canonical per-tick workflow (Python reference, file:line)
- **Schelling** (`models/schelling.py`): `SchellingModel.step:339` → random activation → `SchellingAgent.happy:134`
  (satisfaction) → `empty_cells:106` → `rng.choice:158` (relocate rule) → `move_to:110` → record
  `mean_same_kind_fraction:308` / `count_unhappy:327`.
- **Sugarscape** (`models/sugarscape.py`, `sugarscape_agents.py`): `step:715` → `SugarField.grow:81` → random
  activation → `SugarView.look:136` → `rule_m_choice:194` → `move_to:151`/`harvest:154` → metabolism → death →
  `_reap:699` → record.
- **ZI** (`models/zi_traders.py`): `run_period:422` → `reset_period:73/186` → tick loop → `ZITrader.step:190`
  (`rng.randint:209/213` quote) → `post_bid/ask:141/144` → `Market._execute:115`/`_settle:227` → quiescence →
  `competitive_equilibrium:304`.
- **Axtell** (`models/axtell_firms.py`): `run_period:505` → draw agent w/ replacement:508 → `candidate_firms:248`
  → `conditions:261` → `optimal_effort:146` → `utility:132` → argmax+ties:317 → tie-break `rng:322` →
  `commit:277` → snapshot:572.
- **DGA** (`models/sugarscape.py`, `sugarscape_agents.py`, `sugarscape_genetics.py`): `step:715` → `grow:81` →
  movement `TwoGoodSugarAgent._choose:445` (`cobb_douglas_welfare:359`) → `harvest_both:184` → `Market.run:838`/
  `_trade_pair:858` (`mrs:462`/`reservation_mrs:473`) → `pay_metabolism:514` (Leontief death) → `_reap:699` →
  `_reproduce:793` → `can_reproduce:532` → `make_child:593` (`inherit_theta`, breed flip, γ/δ) → record.
