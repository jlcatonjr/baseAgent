# AgenticCapital integration — metaplan (coordination of plans P0–P6)

- **Date:** 2026-09-29 · **Owner:** baseAgent orchestrator for James Caton (harness) · **Status:** COMPLETE 2026-09-29: P0–P6 done, P1–P5 merged (plan REVISED v3 (second `@conflict-auditor` pass applied))
  (after four `@adversarial` reviews, a `@conflict-auditor` pass, two `@security` gate reviews and an OpenRouter
  docs check, 2026-09-29)
- **Written for:** James Caton (harness), Kevin Vallier (simulation; GitHub `selfreferencing`), John Schuler
  (drafting), and the agents executing the plans.
- **Inputs:** Kevin's Vernon Smith program note and Experiment 1 spec (Part A v2.4.1 §A12–A13; Parts B–D
  v0.3.1), the Struski review, `HARNESS_ALIGNMENT.md`, and the evaluation delivered to Jim on 2026-09-29.

## 1. Aims (operator directives, 2026-09-29)

1. Proceed with the evaluated sequence: deliver what Kevin's spec needs from the harness, merge Kevin's work,
   add the information treatment, and bring Kevin's CDA, strategies and a call auction into the repository.
2. **Kevin's models stay in Python** (Kevin's language).
3. **Add a WebAssembly integration for compatibility**, as a cheap build; the toolchain install is approved.
4. **Verify the LLM integration with cheap models**, using the OpenRouter key in the repo-root `.env`.
5. **Merge Kevin's three branches as-is**, results included.
6. Every plan, and this metaplan, is audited and revised before implementation.

## 2. The plans

| Plan | Scope | Main outputs |
|---|---|---|
| **P1** Merge Kevin's branches | Security scan (tips, history, compressed results); merge `--no-ff`; keep root `pytest` green; run Kevin's tests at their pinned harness | Kevin's work on `main`; `pytest.ini` `testpaths`; `Projects/AgenticCapital/.gitignore` |
| **P2** Harness model access | A12 items 1–6: `Ask.meta`; canonical OpenRouter chat + Jev backends from a frozen, checked profile; Node opt-ins + Jev cost fix; registry `prompt_regime`; guard test; live preflight; tag + re-pin manifest | `augment/manager.py` (additive), `augment/backends/openrouter.py`, snapshots, `openrouter_backend.mjs`, registry, tag `harness-a12-v1` |
| **P3** Hayek information | History, own-quote (Tier-B parity) and schedule views as grants; `InformedLLMTrader`; placebo and manipulation checks | `models/cda/information.py` |
| **P4** CDA, strategies, call auction | `ObservedMarket` + `ShoutFeed`; `CDAMarketModel` with `harness`, `kevin_cda` and `call` institutions; ZI-U, TAKE, ZIP, GD; draw-level parity with Kevin's code | `models/cda/` package |
| **P5** WASM compatibility (minimal) | Patch and re-review the toolchain installer; rebuild; `cda` + `call` host worlds; actuator-fidelity identity; Python↔JS side-by-side; one live cheap-model cell | `wasm/demo/model-hosts.mjs` worlds, installer fixes, `paid_cell.mjs` seam |
| **P0** Decisions packet | Decisions only people can make, stated neutrally with a separate recommendation | `P0-decisions-packet.md` |
| **P6** Close-out | Memo to Kevin and John (offers, not assignments), finalized P0, summary, final audit, merges | memo, summary |

**Composition (same sentence in metaplan, P3, P4):** P4 step 1 ships `CDAMarketModel(information="none")` with a hook that calls `models.cda.information.mint(model, trader, treatment)`; P3 owns `information.py` only and never edits `model.py`.

## 3. Dependencies and order

```
P1 ──────────────► P2 step 7 (compatibility)      P1 ──► P4 step 4 (parity; needs Kevin's code + controls)
P2 merged (registry column) ──► P4 step 6, P3 step 5 (registry rows)
P4 step 1 (model core) ──► P3 steps 3–5 (P3 branches from ac-p4-models; merges after P4) 
P4 merged ──► P5 host worlds (P5 does not need P3: the information treatment is deferred there)
P2 merged (Node receipts) ──► P5 step 7 (live cell)      P5 steps 1–2 (installer, rebuild): start now
P0: drafted early, finalized after P2–P4         P6: after P0–P5
```

Lanes: **P1 first** (small, unblocks two steps). Then **P2 and P4 in parallel**, with P3's view code in parallel
and its wiring after P4's core. **P5's installer patch and rebuild start immediately**; its host worlds wait for
P4.

## 4. Shared-file map (conflict prevention)

| File or area | Owner | Rule |
|---|---|---|
| Kevin's nine pinned harness files | **P2 only** | Only `augment/manager.py`, additively. The other eight stay byte-identical to `7cc1600` (verified 2026-09-29); the P2 guard test also runs on P3/P4 branches. `models/zi_traders.py` is edited by no plan. |
| `augment/backends/openrouter.py`, `augment/backends/snapshots/` | P2 | new |
| `experiments/battery/openrouter_backend.mjs` | P2 | opt-in options + Jev cost fix only; P5 consumes |
| `experiments/harness/registry.csv`, `spec.py` | P2 (column) → P3/P4 (rows) | rows rebase on P2 |
| `models/cda/` (package, incl. `model.py` and its trace output) | P4 | new; P3 never edits `model.py` |
| `models/cda/information.py` | P3 | new; called through P4's hook |
| `wasm/wasm-artifacts/` (rebuilt components; gitignored) and P5's offline fail-closed JS test | P5 | build outputs are not committed |
| `experiments/harness/a12_live_preflight.py` | P2 | live preflight script (not under `scripts/`, which `researchteam update` manages) |
| `wasm/demo/model-hosts.mjs`, driver flags, `wasm/experiments/baseline-battery.mjs`, `experiments/battery/paid_cell.mjs` | P5 | additive |
| `wasm/scripts/00-install-toolchain.sh`, `wasm/scripts/build-endojs.sh`, `wasm/endojs/` lockfile | P5 | security fixes |
| `pytest.ini`, `Projects/AgenticCapital/.gitignore` | P1 | `testpaths = tests`; ignore `experiment1/baseAgent/` |
| Files added by Kevin's branches (`experiment1/**`, the Struski review and script, the Vernon Smith note) | P1 (merge only) | read-only for everyone else |
| `Projects/AgenticCapital/references/bibliography.bib` | `@reference-manager` (for P3/P4) | created if absent |
| `tests/test_*.py` for each plan | that plan | new files only |
| `Projects/AgenticCapital/integration/**` | orchestrator; P2 writes `harness-a12-v1-repin.md` | |
| `references/security-decisions.log.csv` | orchestrator (records `@security` verdicts) | append only, byte-safe |
| `Projects/AgenticCapital/STATUS.md`, `workSummaries/` | P6 | |

## 5. Gates

- **Human decisions (P0):** not needed for implementation; needed before paid experiment runs.
- **Security:** Kevin's merge — CONDITIONAL PASS, condition met (133 compressed files scanned, 0 hits), recorded;
  the history scan is part of P1. Toolchain installer — **HALT**, recorded; P5 patches it and requests
  re-review before any install. Key handling — `@security` reviews P2's Python backend and the Node path **before** P2 step 8 and P5's live cell.
- **Hygiene (Rule 2):** `@code-hygiene` on each code branch before merge.
- **Spend:** enforced in code before each call, cumulative per plan across all its processes (chat and Jev):
  P2 ≤ $0.40, P5 ≤ $0.15 (total ≤ $0.55 of the $1
  approved). Cheap non-reasoning models; key from `.env` read inside the process; actual spend reported.

## 6. Verification ladder

1. Unit tests; root `pytest` green (Kevin's tests excluded from root collection by `testpaths`).
2. Offline integration with scripted backends.
3. Compatibility with Kevin's real code, in a scratch directory outside any git repository (fixture mode).
4. WASM Level-1 (real Endo.js actuator in node) → Level-2 (rebuilt components, conformance 4/4, actuator-fidelity
   identity).
5. Live cheap-model runs within the caps.

## 7. Coordination protocol

- One branch per plan (`ac-p1-merge`, `ac-p2-harness`, `ac-p3-hayek`, `ac-p4-models`, `ac-p5-wasm`); fetch `main`
  before each merge; merge only after audits.
- Steps CSVs in `tmp/by-week/2026-W40/ac-<plan>.steps.csv`, updated as steps complete.
- **Rule 9 cadence (recorded deviation):** `@adversarial` and `@conflict-auditor` run on every plan before
  implementation (done) and at each plan's merge-ready milestone, rather than after every step. Reason: steps
  within a plan are small and share files; per-step reviews would multiply cost without adding coverage. A
  step that changes a plan's scope triggers an immediate re-review of the affected plans.
- Kevin's files are read-only. Anything that would change Kevin's code, pre-registration or config (re-pin,
  renderer use of the new views, in-repo harness path) is **offered** in P6, not done.

## 8. Out of scope

Paid Experiment 1 runs; edits to Kevin's code or config; the capacity/rent/entry layer (needs P0 ratifications);
posted offer; ports of the new models to C, C++, Rust, Julia or Endo.js; WIT changes.
