# Experiment 1 results guide: structure (draft, awaiting Kevin's Results outline)

Status: draft, 2026-10-28. Plan: `tmp/by-week/2026-W44/exp1-results-guide.plan.md` (Plan B1). A companion to Kevin's
paper v1.0, not a substitute: it renders the registered results in the registered vocabulary and introduces no verdict
of its own.

Spec: `experiment1/spec/EXPERIMENT_1_SPEC_PART_A_CONTENT.md`, Draft v3.7 (2026-10-18). Line numbers are from `main` at
`9edc4b7f`. Key paths come from `analysis/analyze.py`, `analysis/analysis.py` and `config/analysis_v6.json`; they were
read in the code. Only the top-level keys of one real `ANALYSIS.json` were listed (they are unconditional); no sub-key
or value has been read. `[text]` marks an item that `ANALYSIS.json` does not fill. The closed vocabulary is
`label_map.json`. No sentence in the guide goes beyond the rule quoted beside it.

## 0. Banner and identity (one per model; models are never pooled)

- Per model, never pooled; every screened model reported whatever the direction: spec :1113-1114; scope of the
  guarantee :1390-1392. Keys: `model`, `plan_sha`, `cohort`, `analysis_code`, `exploratory` (a flag: true only when the
  analysis ran without the approved plan hash, :1082-1083), `expected_service` (the service identity), `runtime`.
- Two analysis codes: `analysis_code` must equal the hash recorded for this model in `results/t51/README.md:36-41`
  (`881628d9…` for gpt-4o-mini, gemma-4-31b-it-deepinfra and gemini-3.1-flash-lite; `c19e0494…` for jev-1.13). The
  file's SHA-256 is checked against the same lines.
- `inference` (the configuration's sentence, verbatim) is printed once per model: spec :1294, "every conclusion from a
  bootstrap interval is approximate, and the report says so for all of them."

## 1. What was asked [text]

- A1 purpose and the follow / add / subtract answers: :347-363. `[verify: Gode and Sunder 1993]` (:352) resolved
  before publication (proposed to Kevin: `(Gode and Sunder 1993, 119)`, key `GodeSunder1993`).
- Q1-Q6: :365-376. Estimand (temperature 1.0, `top_p` 1): :378-381.

## 2. Design at a glance [text]

- Cells :738-753; diagnostics :755-776; seeds :823-830; incomplete cells :831-835.
- Measures M1-M10 :852-877. The analysis uses M1 (`eff`), M3 (`abs_err`), M4 (`rms_err`, C5's safeguard), M2
  (`trades`, `traded`) and M7 (`exposure_share`, `realized_loss_share`).
- The contract and table C1-C8 :1117-1132; claims :1134-1137; rules :1139-1169; intervals and the fallback
  :1171-1178; margins :1334-1350.

## 3. The confirmatory family, per contrast (C1 … C8)

For each Cn, from `contrasts.Cn`:
- `classification`, mapped through `label_map.json`.
- C1-C4 and C7 (three-way, :1141-1146): `diff`, `se`, `method`, `equivalence_interval` (98.75%),
  `directional_interval` (99.375%), `welch_directional_interval` (description only, :1177-1178), `n_llm`,
  `n_llm_undefined`, `n_comparator`, `delta`, `level`. Both intervals are drawn.
- C2 and C4 below 80% trading (:1152-1154): `runs`, `runs_trading`.
- C5 (:1147-1151): `diff`, `se`, `method`, `interval`, `activity_safeguard`, `dispersion_safeguard`, `runs`,
  `runs_trading`, `material`.
- C6 (:1155-1162): `rates.exposure_share.{llm_mean, llm_n, llm_undefined, llm_ucb, ziu_mean, ziu_lcb}`, the same for
  `rates.realized_loss_share`, `tau`, `runs`, `runs_trading`.
- C7: `direction` (always "Tier B minus Tier A").
- C8 (:1163-1168): `per_control.<TAKE|ZIP|ZIP-posted|ZIP-tuned|GD>.{diff, lower, method}`, with "not powered: failing
  to establish it is not evidence of conformity or of inferiority" beside it.
- A `method` of "distribution-free (degenerate sample)" carries the :1175-1177 sentence.

## 4. Cell labels

- `labels['LS-B']` and `labels['LT-B']` (cell_label of C1+C2 and C3+C4): :1324-1332.
- `labels['LL-B']` ("price: " + C5), with "centering only": :1149-1151.
- `labels['LS-U']` ("discipline: " + C6): :1155-1162.
- `labels['Tier B minus Tier A (LS-B against LS-A)']` (C7): :1328-1329.
- `labels['LS-B against the informed controls']` (C8): :1163-1168.
- Mandatory sentence (:926-928): "Failing to establish that LLM traders beat a benchmark is not 'subtract'."

## 5. Beside every claim

- Lower tail, per cell: `lower_tail.<cell>.{n, mean, minimum, runs_below_comparator_1st_percentile}` (:1294-1296).
- Collapse sensitivity (:1297-1304; it adds no error control): `collapse_sensitivity.C1|C3.{tipping_share,
  probability_unseen, sensitive}` (present only for "equivalent" or "materially higher"); `collapse_sensitivity.C7.
  {LS-B, LS-A, sensitive}` for any resolved C7; `collapse_sensitivity.C8` for "outperforms all informed controls". The
  qualifier is part of the label string (`label_map.json`, `qualifier`).
- "Approximate": the `inference` sentence, beside every bootstrap classification (:1294).
- The 80% trading gate for C2, C4, C5 and C6: `contrasts.Cn.runs_trading` / `runs` (:1152-1154).

## 6. Denominators

- Incomplete cells: `incomplete_cells.<cell>.{present, planned, missing, eff_mean, note}` (:831-834, :1111-1113). A
  missing key means no incomplete cell.
- `pilot_runs_excluded` (:1111); `runs_of_other_cohorts_excluded`.
- Unusable replies per model and cell (:924-925). [text: not in `ANALYSIS.json`; source to be named from the run
  results' call accounting.]
- Runs set aside for reasoning. [text: not in `ANALYSIS.json`; source `spec/AMENDMENT-T5-1-reasoning-run-rule-draft.md`
  and its record, to be confirmed.]

## 7. Beside the family, never inside it

- Robustness at temperature zero (:1361-1378): `robustness.labels.<C1..C8>`, `robustness.t0_classifications.<Cn>`
  (shaped as in section 3), `robustness.cells.<LS-B-t0|LT-B-t0|LL-B-t0>.{runs, required, declared}`,
  `robustness.t0_screen.{outcome, passed, unusable, prompts, cutoff, reason}`, `robustness.note`.
- Side runs (`side_runs.note`): `side_runs.finer_grid.{status | runs, planned, d_spacing_5, d_spacing_1, agree, note}`
  (:772-776; without agreement a price-discovery claim reads "on the spacing-5 grid only"); `side_runs.extensions.<cell>.
  {runs, planned, eff_mean, abs_err_mean, trading_share, note}` (:753, :1360); `side_runs.robustness.<cell>.{runs,
  planned, note}` (counts only).
- Reversed-menu diagnostic (:757-771). [text: not in `ANALYSIS.json`; `sim/diagnostics.py` output, to be named.]

## 8. Descriptive

- The institution interaction: `interaction` (null, or `{estimate, ci95, note}`) (:383-388, :1354-1357), with its
  three-way reading sentence (:1355-1357) every time.
- H-SC / Q5 scarcity (:1358-1359). [text: `analyze.py` computes no H-SC measure; only the `side_runs.extensions`
  summaries.]
- John's Bayesian supplement (`plan/bayesian_analysis_plan_v1.md`; frozen as `secondary_analysis`). [text, labelled as
  John's; its own outputs.]

## 9. The decisions-only model (jev-1.13 only)

- Label "argmax policy over whole options (decisions-only model)" (:1380-1381). [text: renderer text.]
- Temperature-zero entries: `robustness.labels.<Cn>` = "no T=0 variant" (:1383).
- The argmax check: `decisions_only_argmax.{replies_checked, unverifiable, note}` (:1383-1388); under the departure
  also `reporting_unit`, `below_argmax_within_unit`, `below_argmax_by_phase_cell`, `strict_check`.
- The departure: `departure.{label, record, record_sha256, plan_frozen_under, analyzed_under}`, printed in its own
  wording (`plan/ANALYSIS_FROZEN_v7.json` `departures[0].label`; record `plan/T5-1-DEPARTURE-jev-argmax-0.01.md`), with
  `strict_check` beside it. Spec v3.7 (18 October) predates the departure (24 October).

## 10. Mandatory labels [text]

- jev-1.13's departure (section 9).
- gemini-2.5-flash-lite withdrawn and gemma-4-31b-it (Crusoe) stopped, with their counts: from those two rows of
  `results/t51/README.md`'s models table only; the allowlist names them. Source of the withdrawal and the move:
  config v17 :3, config v19 :3 and `plan/T5-1-APPROVED-v19.json` :12 (as the explainer's Appendix).
- The #231 errata and the trigger-prompts exception: open until Kevin confirms them.
- The Bayesian plan's §4.3 reweighted sensitivity analysis (`plan/bayesian_analysis_plan_v1.md:334`): not yet run.
- The scope of the guarantee (:1390-1392): any statement across models is description.

## Open for Kevin

1. The 80% trading string: the spec says "unassessable: the market did not function"; the code emits "unassessable:
   fewer than 80% of runs traded". Proposed: render the code's string with the spec's sentence beside it.
2. Three temperature-zero strings and one C6 string with no spec text: "T=1 not completed"; "not checked at T=0: the temperature-zero screen
   has no recorded outcome"; "… is not declared in the configuration"; and the C6 all-undefined rate string. Proposed:
   render each with "(code text; no spec sentence)".
3. An incomplete LL-B renders "price: not completed: LL-B has n of N planned runs", not the bare "not completed" that
   LS-B and LT-B get. Proposed: render as emitted.
