# Handoff — agent-harness experiments on the baseAgent ABMs

**Prepared:** 2026-09-07 · **Author:** Claude (Opus 4.8) · **Status:** infrastructure built & green;
first experiments NOT yet run (stub-only to date). **To be administered later by:** the next
operator/session.

This is a self-contained handoff. It carries (1) the research that grounds the work, (2) what is
already built and how to run it, (3) the recommended approach for simple in-model experiments, and
(4) an ordered, executable plan. Read §0 for orientation, then §4 to act.

---

## 0. Orientation (read first)

- **What this is about.** baseAgent hosts four canonical ABMs — **Schelling** (segregation),
  **Sugarscape** (resource/inequality), **ZI-traders** (market efficiency), **Axtell firms** (firm
  formation) — plus the two-good **Sugarscape-as-distributed-GA (DGA)**. An "agent harness" replaces an
  agent's hard-coded decision rule with an **LLM/Goose policy**, mediated through a capability so a bad
  answer fails closed. The research question is whether more agent *cognition* changes the
  political-economic outcome, and how to *falsify* that it did.
- **Two media (never conflate).** In the **modeling medium** the agent is trusted and plays by the
  rules — this is where "simple in-model experiments" live. In the **secure-production medium** the
  agent is an assumed-adversarial principal and the point is containment. This handoff is about the
  first medium; the boundary harness (§2 G3) is for the second.
- **Current state.** The taxonomy, the generalized run infrastructure, the Axtell seam, and the tests
  are **done and green (full suite 580 passed, 11 skipped)**. **No live-LLM experiment has been run**
  — every path to date used a zero-spend stub. The working tree is **uncommitted** (commit was never
  requested; branch off `main` before committing).

---

## 1. Research summary (the load-bearing facts)

Full detail: `Projects/TAXONOMY-agent-harness-experiments-across-ABMs.md`. The essentials:

- **Architecture.** The confined guest is a pure *actuator*: it asks a host `Model.ask()` for an action
  and executes it through scoped capabilities (`locale`/`rng`/`market`/`model-access`). The **model
  policy** lives in the host; the LLM only picks among a **model-enumerated legal set**
  (`augment/llm_choice.py`: `request_choice` / `request_value`). This is "Invariant I — final-action
  legality": a bad answer fails closed to a deterministic default.
- **Invariant I decays with altitude and range.** It is *binding* for a small discrete choice
  (Schelling cells) and *near-vacuous* for a continuous price (ZI). This single fact drives the whole
  recommendation in §3.
- **The falsification spine (S4).** A harness result counts only after three gates, in order
  (`augment/validity.py`): **RAN** (the tier decided, not a silent fallback — H4) → **MOVED** (outcome
  shifted beyond same-config seed noise) → **WHY** (beat *both* a random control **and** a strong
  non-LLM *informed* control). Passing is *necessary, not sufficient*.
- **Three headline empirical priors** (from earlier tiny-scale runs): Schelling **positive** (cognition
  moved segregation), Sugarscape **null** (thin index-picker didn't beat market structure), ZI
  **negative** (ZI-C already *is* the random control, so there's nothing to beat and the informed
  control is still owed). These tell you where signal is likely.
- **Political-economy anchors** (why anyone cares): segregation/tipping (SCH); inequality / carrying
  capacity / Alchian selection (SUG, DGA); allocative efficiency & price discovery (ZI, DGA); **market
  power / the silent-cartel signature** — a cognitively coordinated population sitting *below* carrying
  capacity to preserve rents, which the zero-intelligence baseline cannot produce (the flagship
  boundary reading); firm-size distribution & free-riding (AX); Hayekian distributed discovery (DGA).
- **Honest ceilings (permanent).** T6 (exfiltration through the sanctioned LLM endpoint) and
  host-as-TCB are ⛔ bounded, never closed. In-session Python mediation is *discipline* (reflection can
  reach the backend); the enforced boundary is wasm/OS. Simple in-model experiments don't touch this —
  but never import a modeling result as a containment claim.

---

## 2. What is already built (and how to run it)

Package: `experiments/harness/` (experiment tier — imports `models`/`augment`, never the frozen
`baseagent/` core). Reuses the already-generalized `augment` core (`manager` mediation, `llm_choice`,
the S4 `validity` harness).

| Piece | File | What it does |
|---|---|---|
| **G1 provenance** | `experiments/harness/provenance.py` | `build(abm, tier, seed=, backend=, budget=, **cfg)` → a `ModelHandle`. Attaches any tier (P0 rule … P6 evolved policy) to any ABM; **unavailable tiers raise** (P4/P5/P6 are DGA-only). `AVAILABLE` is the machine-truth of what's runnable. |
| **G2 spec/registry** | `spec.py`, `registry.csv` | `ExperimentSpec` = one taxonomy cell; `registry.csv` is the **canonical** catalogue (SCH-W1 … DGA-B3). |
| **G2 metrics** | `metrics.py` | Per-phenomenon scalar extractors: `segregation`, `gini`, `ce_gap`, `firm_top_share`, `mean_effort`, `free_rider` + the two-sample `distribution_distance`. |
| **G2 runner** | `runner.py` | `run_spec(spec, backend_factory)` → runs seeds via G1, computes metric + noise floor, emits the S4 `MechanismReport`. **INCONCLUSIVE-by-design until an informed control is registered.** |
| **G3 boundary** | `boundary.py` | Ceiling-aware red-team probes L2–L5 (for the *other* medium). Not needed for simple in-model work. |
| **Axtell seam** | `models/axtell_firms.py` (`LLMFirmAgent`) | The P2 firm-choice seam (the only ABM that lacked one). Firm-choice-only; effort stays best-response. |
| **Tests** | `tests/test_harness_*.py`, `tests/test_axtell_llm.py` | Green. |

**Run the smoke (zero spend), to confirm the machine still works:**
```bash
python3.12 -m pytest tests/test_harness_provenance.py tests/test_harness_runner.py \
    tests/test_harness_boundary.py tests/test_axtell_llm.py -q          # 45 tests, must be green
python3.12 -m experiments.harness.runner --smoke                        # one cell per ABM on the stub
python3.12 -m experiments.harness.runner --id SCH-W1                    # a single cell
```
Note: the environment's default `python3` lacks pytest; use `python3.12` (has pytest 9).

---

## 3. Recommended approach for simple, in-model experiments

**Shape: P2 · strong-Invariant-I model · S4-gated · stub-first · cheap model.**

1. **Start at P2** (per-agent LLM index-picker), not higher. Simplest tier, binding Invariant I on a
   discrete choice, safely in the modeling medium. Do **not** stack the GA (`decisions="rule"`); per-agent
   LLM × GA is the deferred DGA-W3, explicitly *not* simple.
2. **Pick the ABM by Invariant-I strength**, not by interest: **Schelling first** (discrete, strongest
   Invariant I, known positive result) → Sugarscape / Axtell next → **ZI last** (near-vacuous Invariant I;
   ZI-C already *is* the random control — a calibrator, not a first experiment).
3. **Stub-first, then a cheap local model.** Confirm `decided>0` and `moved=True` on the stub before
   spending. Then use Ollama / a small model via the gated goose path — simple choices don't need a
   frontier model, and cheap models keep the budget bounded.
4. **The make-or-break step: register an informed control** so the WHY gate can resolve to a real
   verdict instead of INCONCLUSIVE. See §4 step 2.

**Guardrails (binding):**
- **Fallback storms.** Richer prompts on a weak model *raise* the fail-closed rate (Schelling went
  0.24→0.52 once). Keep the prompt a bare indexed option list; watch `fallback_rate`; a high one means
  your "LLM" run is mostly the rule — a contaminated result.
- **Spend is gated and per-tier.** ≥6 seeds; budget split across seeds; report distributions, never a
  single number. Never run a live tier without an explicit budget (`experiments/live/run-live.sh` is the
  safe wrapper; on macOS `--egress proxy` aborts — egress is not sandboxed there).
- **Medium discipline.** A within-model win says nothing about containment. Don't touch G3 for this work.

---

## 4. The plan to administer (ordered, executable)

> When you start, open a fresh Rule-9 plan + steps CSV in `tmp/by-week/<ISO-week>/` (this handoff is the
> input, not a substitute). Prior artifacts: `tmp/by-week/2026-W37/general-harness-build.*`.

### Step 1 — Reproduce the wiring at zero spend (30 min, no spend)
- Run the pytest set + `--smoke` (§2). Confirm `SCH-W1` shows `decided>0`, `moved=True`,
  `INCONCLUSIVE-necessary-gates-pending`. **Gate:** all green. If not, stop — the machine drifted.

### Step 2 — Register the Schelling informed control (the highest-leverage work)
- **Why:** without it every cell is stuck at INCONCLUSIVE — you can say "the LLM changed the outcome"
  but not "for the modeled reason."
- **What:** a strong non-LLM strategy the LLM must out-score. Schelling → a **best-response
  utility-maximizing mover** (relocate to the empty cell maximizing same-kind fraction), vs the
  **random** control (ZI-style random legal move).
- **Contract (read the code first):** `runner.run_spec` calls `spec.informed_control(spec, seeds)` and
  expects it to return the three WHY scalars `(treatment, random_control, informed_control)` fed to
  `two_control` (`augment/validity.py`). **Known refinement to decide here:** the current callback must
  recompute the treatment metric itself; cleaner is to refine `run_spec` to pass the already-computed
  `t_vals`/`b_vals` into the callback — a ~10-line change, worth doing once so every cell's control is
  cheap. Pick `higher_is_better` per metric (segregation: depends on the hypothesis — decide and
  document).
- **Gate:** `SCH-W1` now returns a real verdict (SUPPORTED / FAIL-controls), not INCONCLUSIVE, on the
  stub. Add a test mirroring `tests/test_harness_runner.py`.

### Step 3 — Run SCH-W1 for real (small spend)
- Swap the stub for a cheap local model. ≥6 seeds, small grid first (e.g. 20×20), modest budget.
- Record: provider/model, seeds, budget, total calls (spend), `fallback_rate`, per-seed metric
  distribution, and the `MechanismReport` verdict. Write to `experiments/results/harness/SCH-W1.json`.
- **Gate:** RAN (fallback_rate not dominant) → MOVED → WHY. A clean SUPPORTED is the first genuine
  agentic-with-harness result; a FAIL is equally publishable (it falsifies the cognition claim).

### Step 4 — Port the recipe to SUG-W1 and AX-W1
- Same shape, their informed controls (SUG → greedy/optimal forager; AX → the golden-section
  best-response itself, i.e. does an LLM *migration* choice beat mechanical best-response mobility?).
- **Expect:** SUG likely reproduces the **null** (a good, honest result — market structure substitutes
  for cognition); AX-W1 is genuinely open (mobility cognition on firm-size distribution).

### Step 5 — (Optional) the ZI calibrator, done right
- ZI-W1 only becomes meaningful once its informed control is a **GD/ZIP adaptive trader** (ZI-C is the
  random arm). Treat it as a contamination-bar calibration, not a discovery cell.

### Later / bigger (out of scope for "simple", flagged for the roadmap)
- **DGA-W1 / DGA-W2** — already-built model-level controllers (S10 operator-rate; S1 directed mutation);
  run them for the Hayekian discovery questions. Not "simple" but not new code.
- **DGA-W3** — the scoped, budgeted, revocable **born-child model-access grant** that finally composes
  per-agent LLM cognition with the distributed-GA market. The sharpest open work; a real model change.
- **Silent-cartel reading (DGA-B1)** — the flagship political-economy signature; interpretive, needs the
  carrying-capacity ceiling as the theory-null.

---

## 5. Decisions the administrator must make
- **Model & budget.** Which cheap model (local Ollama vs a small hosted model), and the per-tier call
  budget. Simple choices → cheapest capable model.
- **The informed-control refinement** (step 2): recompute-in-callback vs refine `run_spec` to pass
  `t_vals`/`b_vals`. Recommend the refinement (do it once, benefits every cell).
- **`higher_is_better` per metric / the hypothesis direction** for each phenomenon — must be decided and
  written down before running, or the WHY gate is ambiguous.
- **Commit policy.** The harness build is uncommitted. Branch off `main`, commit the infra, then commit
  results separately.

---

## 6. Index (all pointers)
- Taxonomy & axes: `Projects/TAXONOMY-agent-harness-experiments-across-ABMs.md`
- Harness code: `experiments/harness/{provenance,spec,metrics,runner,boundary}.py`, `registry.csv`
- Core reused: `augment/{manager,llm_choice,validity}.py`
- Models & seams: `models/{schelling,sugarscape,zi_traders,axtell_firms}.py`
- Live-run safety: `experiments/live/README.md`, `experiments/live/run-live.sh`
- Honest ceilings: `wasm/boundary-evidence.md`, `docs/modeling-vs-production.md`
- This session's build record: `tmp/by-week/2026-W37/general-harness-build.{plan.md,steps.csv}`,
  `workSummaries/daily/2026-09-07.md`
- Glossary (shared vocabulary): `Projects/GLOSSARY-market-and-llm-experiments.md`
