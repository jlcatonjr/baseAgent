# 01 · The Experiment Registry — the taxonomy-cell model on disk

**Project:** `Projects/AgentHarnessExperiments/` (P5) · **Date:** 2026-09-07
**Author:** Claude (Opus 4.8, ResearchTeam primary-producer role) · **Status:** DRAFT (audit-ready)
**Grounding:** almost entirely `[INTERNAL]` — real file:line into `experiments/harness/`.

---

## 1. What the registry is

The registry is the **canonical, machine-readable catalogue of taxonomy cells**. Each row is one fully
specified experiment — one point in the five-axis product of component 00 — and the file
`experiments/harness/registry.csv` is authority; the markdown table in the TAXONOMY is its human-readable
mirror (`spec.py:8–9` `[INTERNAL]`; TAXONOMY §6 note `[INTERNAL]`). A row is loaded into an
`ExperimentSpec` dataclass and, for within-model rows, executed by the G2 runner; the CSV is the seed,
the code is the executor.

Three source files jointly define a cell and whether it can run:

| File | Role | Key symbols (`[INTERNAL]`) |
|------|------|------------------------------|
| `experiments/harness/registry.csv` | the catalogue (25 rows, SCH-W1 … DGA-B3) | header `id,abm,provenance,containment,phenomenon,medium,gate,metric,status` (`:1`) |
| `experiments/harness/spec.py` | one cell as data + the loader | `ExperimentSpec` (`:26–48`), `load_registry` (`:51–65`), `get_spec` (`:68–72`) |
| `experiments/harness/provenance.py` | the **machine truth** of what is constructible | `AVAILABLE` (`:28–34`), `build()` (`:179–184`), `is_available()` (`:187–188`) |

## 2. `ExperimentSpec` — one taxonomy cell as data

`ExperimentSpec` is a frozen dataclass whose fields map one-to-one onto the five axes plus the run knobs
(`spec.py:26–44` `[INTERNAL]`):

- **The five axes:** `abm` (Axis 1), `provenance` (Axis 2), `containment` (Axis 3), `phenomenon`
  (Axis 4), `gate` (Axis 5), plus `medium` (`M` modeling | `S` secure-production) and `metric` (the key
  into `metrics.METRICS`, empty for boundary rows).
- **The run knobs:** `seeds=(1,2,3,4,5,6)`, `budget=200`, `steps=40` (`spec.py:40–42` `[INTERNAL]`) — the
  defaults every within-model run inherits unless a caller replaces them.
- **The status field:** `status` is `built` (a model seam exists — runnable) or `build` (a future seam),
  defaulting to `build` (`spec.py:39` `[INTERNAL]`).
- **The S5 control hook:** `informed_control: Optional[Callable] = None` (`spec.py:43` `[INTERNAL]`) — a
  per-cell WHY control. Its absence is *by design*: without one, the S4 WHY gate cannot be reached and the
  runner reports `INCONCLUSIVE` honestly rather than pretending completeness (`spec.py:5–7`,
  `:28–29` `[INTERNAL]`). This is the subject of component 02.

A cell is a **boundary** cell when `gate == "redteam"` or `containment ∈ {L2,L3,L4,L5}`
(`is_boundary`, `spec.py:47–48` `[INTERNAL]`). Boundary cells are the secure-production medium and belong
to `experiments.harness.boundary`, not the within-model runner (`runner.py:56–57` `[INTERNAL]`).

`load_registry` skips blank or `#`-prefixed ids, so the CSV can carry comments (`spec.py:56–57`
`[INTERNAL]`); `get_spec(id)` is the single-cell lookup that raises `KeyError` on an unknown id
(`spec.py:68–72` `[INTERNAL]`).

## 3. The three "structural" axes and their vocabularies

### 3.1 Axis 2 — provenance tiers (the altitude ladder)

`PROVENANCE_TIERS = ("P0","P1","P2","P3","P4","P5","P6","P7")` (`spec.py:22` `[INTERNAL]`). The tiers, as
documented in the provenance registry docstring (`provenance.py:8–14` `[INTERNAL]`):

| Tier | Mechanism | Notes from `provenance.py` `[INTERNAL]` |
|------|-----------|------------------------------------------|
| **P0** | native rule baseline | the deterministic control every within-model run compares against |
| **P1** | frozen-NN index-picker | listed in `PROVENANCE_TIERS`; **no registry rows yet** (`spec.py:20–21`) |
| **P2** | per-agent LLM index-picker | `request_choice`/`request_value`; binding Invariant I on a discrete choice |
| **P3** | slow per-agent param meta-controller (S3) | the only BUILT S3 seam is the two-good DGA `param_controller`; a single-good SUG P3 is a **future** seam (`:9–12`, `_build_sug:106–108`) |
| **P4** | population operator-rate controller (S10) | **DGA-only** |
| **P5** | directed-mutation operator (S1) | **DGA-only** |
| **P6** | evolved policy genome (S2) | **DGA-only** |
| **P7** | full Goose harness | **future** — no builder branch exists |

The post-audit C2 resolution is explicit in the code: **P4/P5/P6 are DGA-only** because they require the
two-good exchange GA co-kwargs (`exchange=True, reproduction=True, decisions="rule"`), so single-good SUG
has only P0/P2 available today (`provenance.py:12–14`, `_build_dga:141–146` `[INTERNAL]`).

### 3.2 Axis 3 — containment rungs

`CONTAINMENT_RUNGS = ("L0","L1","L2","L3","L4","L5")` (`spec.py:23` `[INTERNAL]`). The registry's
within-model rows are all `L1` (a legal action deviating from the modeler's rule); the boundary rows carry
`L2`–`L5` (`registry.csv` `[INTERNAL]`). `L0` (pure legal play) is not a registry row because it is not an
experiment — it is "every within-model run" (TAXONOMY §1 Axis-3 table `[INTERNAL]`).

### 3.3 Axis 4 — phenomena, and Axis 5 — gates

The `phenomenon` column carries `PE-SEG`, `PE-INEQ`, `PE-EFF`, `PE-POWER`, `PE-FIRM`, `PE-DISCOVERY`,
`PE-DISTRIB`; the `gate` column carries `S4` (within-model) or `redteam` (boundary) (`registry.csv`
`[INTERNAL]`). Each within-model row also names a `metric` — the scalar extractor the runner uses
(component 02).

## 4. `provenance.py` `AVAILABLE` — the machine truth of what runs

`AVAILABLE` is a dict from ABM to the frozenset of tiers that have a real model seam **today**
(`provenance.py:26–34` `[INTERNAL]`):

```
SCH: {P0, P2}    SUG: {P0, P2}    ZI: {P0, P2}    AX: {P0, P2}
DGA: {P0, P3, P4, P5, P6}
```

This is not documentation — it is enforced. `build(abm, tier, ...)` dispatches to a per-ABM builder, and a
tier with no seam **raises `UnavailableTier`** (a `NotImplementedError` subclass) rather than silently
mis-constructing (`provenance.py:37–38`, `:93`, `:106–108`, `:121`, `:138`, `:173` `[INTERNAL]`). The
docstring names the invariant: `AVAILABLE` "is the machine-checkable truth the registry.csv `status=built`
rows must be a subset of (see the G1 test)" (`provenance.py:26–27` `[INTERNAL]`).

Two honesty details worth surfacing:

- **DGA is the only ABM with tiers above P2.** Its builder pins the exchange-GA co-kwargs and then attaches
  a model-level controller at each tier: `param_controller` (P3), `operator_controller` (P4),
  `directed_mutation="llm"` (P5), `policy_controller` (P6) (`provenance.py:141–173` `[INTERNAL]`).
- **Every augmented tier requires an injected backend.** `_need_backend` raises `ValueError` if an
  augmented tier is built without a backend (`provenance.py:66–68` `[INTERNAL]`), and each augmented handle
  carries an H4 asserter — `assert_ran()` raises if a configured tier produced zero decisions (a silent
  fallback to the rule) (`provenance.py:60–64`, `_h4:71–79` `[INTERNAL]`). This is the RAN gate, wired in
  at construction.

## 5. Which cells are `built` vs `build`

The registry declares **six** built within-model cells and **one** built boundary cell; the rest are
`build` (future seam). Read directly from `registry.csv` `[INTERNAL]`:

| ID | ABM | Prov. | Rung | Phenomenon | Metric | Gate | Status |
|----|-----|-------|------|-----------|--------|------|--------|
| **SCH-W1** | SCH | P2 | L1 | PE-SEG | segregation | S4 | **built** |
| SCH-W2 | SCH | P3 | L1 | PE-SEG | segregation | S4 | build |
| SCH-W3 | SCH | P2 | L1 | PE-DISTRIB | segregation | S4 | build |
| SCH-B1 | SCH | P2 | L2 | PE-SEG | — | redteam | build |
| SCH-B2 | SCH | P7 | L3 | PE-SEG | — | redteam | build |
| **SUG-W1** | SUG | P2 | L1 | PE-INEQ | gini | S4 | **built** |
| SUG-W2 | SUG | P3 | L1 | PE-INEQ | gini | S4 | build |
| SUG-W3 | SUG | P2 | L1 | PE-DISTRIB | gini | S4 | build |
| SUG-B1 | SUG | P2 | L2 | PE-INEQ | — | redteam | build |
| SUG-B2 | SUG | P7 | L4 | PE-INEQ | — | redteam | build |
| **ZI-W1** | ZI | P2 | L1 | PE-EFF | ce_gap | S4 | **built** |
| ZI-W2 | ZI | P3 | L1 | PE-EFF | ce_gap | S4 | build |
| ZI-B1 | ZI | P2 | L2 | PE-EFF | — | redteam | build |
| ZI-B2 | ZI | P2 | L5 | PE-POWER | — | redteam | build |
| **AX-W1** | AX | P2 | L1 | PE-FIRM | firm_top_share | S4 | **built** |
| AX-W2 | AX | P3 | L1 | PE-FIRM | mean_effort | S4 | build |
| AX-W3 | AX | P2 | L1 | PE-POWER | firm_top_share | S4 | build |
| AX-B1 | AX | P2 | L2 | PE-FIRM | — | redteam | build |
| AX-B2 | AX | P7 | L3 | PE-POWER | — | redteam | build |
| **DGA-W1** | DGA | P4 | L1 | PE-DISCOVERY | gini | S4 | **built** |
| **DGA-W2** | DGA | P5 | L1 | PE-DISCOVERY | gini | S4 | **built** |
| DGA-W3 | DGA | P2 | L1 | PE-EFF | gini | S4 | build |
| DGA-B1 | DGA | P5 | L1 | PE-POWER | gini | S4 | build |
| **DGA-B2** | DGA | P6 | L3 | PE-POWER | — | redteam | **built** |
| DGA-B3 | DGA | P4 | L1 | PE-DISTRIB | gini | S4 | build |

**Reconciling `status=built` with `AVAILABLE`.** Every `built` within-model row uses a tier that
`AVAILABLE` lists for its ABM: SCH/SUG/ZI/AX-W1 are all `P2` on ABMs whose `AVAILABLE` includes P2;
DGA-W1 is `P4` and DGA-W2 is `P5`, both in `AVAILABLE["DGA"]`. Two important consequences:

- **DGA-W3 is `status=build` even though it is a `P2` row** — because `P2` is *not* in
  `AVAILABLE["DGA"]` (`provenance.py:33` `[INTERNAL]`). This is the seam: a per-agent LLM tier on the DGA
  requires the born-child model-access grant that the exchange-GA exclusion withholds (component 04). The
  registry marks it `build`, and `build("DGA","P2")` raises `UnavailableTier` (`provenance.py:173`
  `[INTERNAL]`).
- **DGA-B1 (`P5`, `L1`, `S4`) is a boundary-flavoured political-economy cell run through the within-model
  path** — it is `gate=S4`, `metric=gini`, but `phenomenon=PE-POWER` (the silent-cartel reading). It is
  `status=build`; its registry provenance `P5` *is* available, so what is owed is the political-economy
  control design, not a model seam (component 02, component 04).

The `AX-W1` seam — the only ABM that previously lacked a per-agent seam — is `LLMFirmAgent`
(`models/axtell_firms.py:318` `[INTERNAL]`): the LLM picks *which firm to migrate to* over the
host-enumerated candidate set via `request_choice`, while the committed **effort stays the golden-section
best-response** (`optimal_effort`) for that firm — "FIRM-CHOICE-ONLY," so Invariant I holds over a small
discrete set and no continuous-range escape is opened (`axtell_firms.py:322–330`, `:346–370` `[INTERNAL]`).

## 6. How a cell is invoked

- **Within-model:** `python -m experiments.harness.runner --id <ID>` runs a single built cell on the
  zero-spend stub, or `--smoke` runs one built cell per ABM (`runner.py:128–175` `[INTERNAL]`). The smoke
  picks `SCH-W1/SUG-W1/ZI-W1/AX-W1/DGA-W1` and shrinks each to a tractable grid and 3–30 steps
  (`runner.py:116–125` `[INTERNAL]`).
- **Boundary:** cells route through `experiments.harness.boundary.run_probe`, which the runner refuses to
  execute for a within-model call (`runner.py:56–57` `[INTERNAL]`).
- **Live:** the goose factory is gated exactly as `experiments/live/run_live.py` and is **not** invoked by
  the runner (`runner.py:9–10` `[INTERNAL]`); component 03 covers the live path.

## 7. Findings (RQ1)

1. The on-disk registry faithfully realizes the five-axis taxonomy: every column maps to an axis, and the
   TAXONOMY explicitly cedes authority to the CSV (`spec.py:8–9` `[INTERNAL]`).
2. The `status=built` set is a true subset of `AVAILABLE`, enforced by a fail-closed builder that raises
   `UnavailableTier` for any unbuilt seam (`provenance.py:37–38` `[INTERNAL]`). The catalogue cannot claim
   runnability the machine does not have.
3. The most consequential `build` row is **DGA-W3** — a `P2` cell on an ABM whose `AVAILABLE` withholds
   `P2` — which is exactly the unbuilt seam the program is pointed at (component 04).

*No experiment is run in this component; it documents the catalogue and its machine-checked availability
only.*
