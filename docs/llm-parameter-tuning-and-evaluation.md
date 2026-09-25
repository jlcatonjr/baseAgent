# LLM Parameter Tuning & Battery Evaluation — Methods Reference

**Purpose.** A reference for writing up an evaluation of the LLM-in-loop / shadow battery results, the
accuracy-driven sampling-parameter tuning, and the TypeSafe **Jev-1.13** decision-model integration.
It records exact metric definitions, the tuning method and its statistics (with caveats), what each
model can/can't be tuned for, the cost model, and the artifacts to cite. Code lives under
`experiments/battery/` and `augment/`; canonical model code under `models/`.

---

## 1. Two batteries, two kinds of measurement

| battery | script | what it measures | metrics recorded |
|---|---|---|---|
| **Shadow** | `experiments/battery/run_battery.py` | single-turn, known-answer decisions (one call = one probe with a known optimal/legal set) | `format_ok`, `reliability`, `accuracy` + Wilson CIs, per (seam, tool-mode, model) cell |
| **In-loop** | `experiments/battery/run_inloop.py` | LLMs drive agents inside a live ABM; emergent outcomes vs the deterministic rule baseline | emergent `deviation`, survival (`pop_dev`, `extinct`), **and** per-call `format_ok`/`reliability`/`accuracy` (added this cycle) |

The **shadow** battery is the rigorous per-call correctness test (a known answer key). The **in-loop**
battery is the behavioural test (does LLM-driven movement change segregation / population / price?), and
it now *also* records the per-call decision metrics from the models' own counters (see §3).

---

## 2. The three per-call metrics (precise definitions)

For every mediated LLM decision the agent asks for ONE option **by index** (`augment/llm_choice.py:request_choice`,
`encode_choices` → `parse_index`). Each response is scored on two independent axes:

- **`format_ok` — faithfulness to structure.** Fraction of LLM-invoked decisions that returned a **valid,
  in-range integer index** (a usable answer). The complement is the fallback rate (unparseable / refused →
  the deterministic rule ran instead).
- **`reliability` — legality / constraint-following.** Fraction whose pick satisfied the task's hard
  constraint. For Schelling / Sugarscape the candidate list is *pre-filtered to legal options*, so
  **reliability == format_ok by construction**; for ZI it is the live axis (a no-loss constraint).
- **`accuracy` — correctness.** Of the **format-valid** picks (truncation-excluded, denominator
  `den = n − truncations`), the fraction that were *correct*.
  - *Shadow*: correct = the known optimal action for the probe (`ctx["optimal"]`).
  - *In-loop*: correct = **agreement with the rule's RNG-free optimal (argmax) set** (`models/sugarscape_agents.py:rule_m_optimal`).
    Well-defined for **Sugarscape** (Rule-M: most sugar, nearest); **degenerate for Schelling** (the in-loop
    rule is a *uniform-random* move → any legal pick "agrees" ⇒ accuracy ≡ format_ok); **not defined for
    ZI / DGA** (their optima need a per-seam definition) ⇒ recorded as `NaN`.

**Ordering.** `accuracy ⟹ reliability ⟹ format_ok`: accuracy is measured only among faithful responses, so a
model can be 100% `format_ok` yet low `accuracy` (well-formed but wrong).

---

## 3. How the in-loop per-call metrics are computed (parity-safe)

- The models already track `llm_decisions` vs `fallback_decisions` (H4 telemetry). `format_ok = llm/(llm+fallback)`.
- Accuracy adds a per-agent `agreed` marker set in the LLM `_choose` when the pick ∈ the rule's optimal
  set (`rule_m_optimal`, computed **without** drawing the agent RNG, so measuring agreement never perturbs
  the run's determinism). Tallied into `agree_decisions` in the model `step()`.
- These are surfaced per cell in `run_inloop.py` (`_rates`) into `summary.csv` columns `format_ok`,
  `reliability`, `accuracy`, `fallback_decisions`, and rendered in `ci_plot.html`.
- **Parity firewall:** all of this runs only on the LLM path; canonical rule-only traces are byte-identical
  (verified: `viz/samples/python-*.trace.json` unchanged; `check_render`/`check_dga` green).

---

## 4. Parameter tuning (accuracy-driven truncation-selection ES)

Script: `experiments/battery/tune_params.py`. Goal: tune each model's continuous sampling genome
(`temperature`, `top_p`, `frequency_penalty`, `presence_penalty` — `augment/llm_params.py:_OPENROUTER_CONTINUOUS`)
to **maximize accuracy**.

**Method.**
1. **Population** of `P` genomes per model. Round 0 = provider default + `P−1` uniform draws in each
   descriptor's `[lo,hi]`.
2. **Fitness** = shadow per-call accuracy at the genome's sampling: reuses `run_battery`'s pure probe
   `GENERATORS` (prompt + `optimal`/`legal` sets) + `run_inloop`'s sampling-aware `OpenRouterBackend`
   (never touches `run_battery._call_once`, which hardcodes temperature — a deliberate fixture-parity
   choice). Probes are **PAIRED** (shared `probe_seed` ⇒ every genome sees the same items in a round),
   which lowers between-genome variance.
3. **Selection** = truncation: keep the top `(1−cull)` by accuracy; refill by cloning survivors and mutating
   via `augment.llm_params.mutate_genome` (bounds/egress guaranteed by `ParamDescriptor.clamp`). Best carries
   unmutated (elitism).
4. **Reporting** uses **out-of-sample re-evaluation** of the final population on a fresh (still paired,
   larger) probe batch — the in-sample selection scores are regression-to-mean inflated and are *never* the
   verdict.

**Genome primitives are reused, not reinvented** (`draw_genome`, `mutate_genome`, `mutate_param`,
`ParamDescriptor.clamp`, `SAMPLING_ONLY_FIELDS`) so every emitted genome is legal and egress-safe.

### 4a. The "within 1 SE of the best" set (statistics + caveats)
For each genome, accuracy is a binomial rate `p = correct/n` (`n` = format-valid picks in the *re-eval*
batch). Per-genome **Wald** SE `SE = √(p(1−p)/n)` (`wilson_se()` — a misnomer; it computes Wald, not the
Wilson score interval). A genome is included when it is **not significantly worse than the best**:

```
best_acc − g_acc  ≤  SE_diff ,   SE_diff = √(SE_best² + SE_g²)
```

Caveats to state in any write-up:
- **1 SE (~68% band), not 1.96** — inclusive by request, not a 95% test.
- `wilson_se` computes the **Wald** SE (understates uncertainty at extreme p / small n).
- The re-eval is **paired** but `SE_diff` assumes **independence** ⇒ conservative (can *over*-include a
  marginally-worse genome; never wrongly excludes a tied one). A paired/McNemar difference test would tighten it.
- `n` is format-*valid* picks, so a model with low `format_ok` has larger SE and a wider set.

### 4b. Method validation (offline, zero-cost)
`tune_params.py --self-test` runs three synthetic landscapes and asserts honest behaviour: **friendly
interior optimum** → climbs to it; **boundary optimum at temp→0** → drives temperature down (does NOT invent
an interior "tuned" winner — the realistic deterministic-task case); **flat landscape** → within-1-SE set =
the whole population (no manufactured winner). This guards against the failure mode where a noisy ES + naive
statistics fabricate a confident result.

---

## 5. Which models can be tuned, and why

Tuning requires exposed sampling params (`MUTATABLE_LLM_PARAMS`). Fail-closed: an unregistered model draws
an empty genome and is **skipped**.

- **Tunable (this round):** `qwen/qwen-2.5-7b-instruct`, `meta-llama/llama-3.1-8b-instruct`,
  `mistralai/mistral-nemo`.
- **Not tunable — reasoning/decision models with no sampling knobs:** `openai/gpt-5-nano` (reasoning model,
  ~246 completion tok/call of internal reasoning; not registered) and **`typesafe/jev-1.13`** (structured
  decision model, `supported_parameters: []`). In the reruns these run at their defaults and serve as
  fixed comparison points.

---

## 6. Jev-1.13 integration (TypeSafe structured-decision model)

- **Not a chat model.** `/chat/completions` 400s ("is a decisions model … use `/api/alpha/decisions`").
  It is absent from the default `/api/v1/models` list but real: `/api/v1/models/typesafe/jev-1.13/endpoints`
  returns full metadata.
- **Modality** `text→decisions`; returns a **typed choice + per-option probabilities + confidence**. Pricing:
  prompt **$0.042/M**, completion **free**; 32k context.
- **API** (reverse-engineered, working): `POST /api/alpha/decisions` with
  `{model, state:<str>, questions:{<name>:{type:"choice", instructions:<str>, criteria:{<idx>:<desc>}}}}`;
  `criteria` is a **record** (index→description). Response: `answers.<name>.choice` (index string) +
  `probabilities` + `confidence`.
- **Backend** `run_inloop.py:JevDecisionsBackend` adapts the shared choice prompt (`N: description` lines →
  `criteria`) → decisions call → returns the index so `parse_index` accepts it unchanged. Routed via the
  `decisions:true` flag on the `DEFAULT_MODELS` entry. Real per-call cost comes back in `usage.cost` and
  folds into the same global `Budget`/cap.

---

## 7. The rerun & how to apply tuned genomes

- `run_inloop.py --genomes <best.json>` applies each model's tuned genome as a **`fixed_sampling`** override
  on its `OpenRouterBackend` (takes precedence over the per-call agent genome). Untuned models
  (gpt-5-nano, Jev) run at defaults.
- Reruns this round cover **schelling / sugarscape / zi (DGA dropped)** × the 5 rerun models. Because the
  in-loop battery now records the per-call metrics, one in-loop rerun yields both the emergent metrics and
  format_ok/accuracy/reliability, tuned-vs-default (the prior `min-noclaude-capped500` run is the default
  baseline). All tuned reruns are **non-canonical** (temp>0), written to fresh runids.

---

## 8. Artifacts to cite (per run dir)

| file | what |
|---|---|
| `experiments/results/tuning/<runid>/rounds.jsonl` | per (model, round) population mean + best of the 3 metrics |
| `.../best.json` | best genome per model + its metrics + `se` + the **within-1-SE set** (`within_1se`, `n_within`) |
| `.../tuning.html` | per-round accuracy trajectory (line/model) + best-genome table |
| `experiments/results/inloop/<runid>/summary.csv` | per-cell metrics incl. format_ok/accuracy/reliability + survival |
| `.../ci_plot.html` | forest plot (point + 95% CI) with a mode-aware **Metrics guide** tab |
| `.../distribution.html` | histogram/density explorer |

---

## 9. Cost model (grounded in measured per-call cost)

Per-call $ measured from the shadow run (`20260920T222046Z` `calls.jsonl`): gpt-5-nano $0.000102, qwen-2.5-7b
$0.000011, llama-3.1-8b $0.000011, mistral-nemo $0.000002; Jev ~$0.00002 (prompt-only). In-loop calls/cell
(measured): schelling 238, sugarscape 499, zi 443.

- **Tuning** (3 tunable models, P=12·R=8·30 probes + re-eval): **~$0.10** (conservative pre-flight bound
  ≤$1.94; the runner aborts before spending if the bound exceeds `--cap`, avoiding mid-round censoring bias).
- **In-loop reruns** (5 models × 3 seams × 50 seeds): **~$8.6** (gpt-5-nano ≈70%). `--seeds 25` ~halves it.
- **Total ≈ $9**; a **$17** global cap gives headroom.

---

## 10. Preliminary findings (from the in-progress tuning round — verify against final `best.json`)

- **qwen-2.5-7b:** per-round accuracy swung 0.57–0.91 (probe-batch difficulty dominates); out-of-sample
  verdict **0.767 ± 0.045, within-1-SE = 12/12** ⇒ **no sampling genome significantly beats the default**.
- **llama-3.1-8b:** tuning raised **format_ok 0.74 → ~0.87** (fewer unparseable answers) with accuracy best
  ~0.85–0.93 ⇒ **genuine tuning signal**, chiefly in parseability.
- **mistral-nemo:** pending (a live smoke earlier showed a mild climb, within-SE included the default).

The headline for the write-up: **sampling-parameter tuning helps some open models (llama) — largely by
improving structural faithfulness — but not others (qwen), and not at all the reasoning/decision models
(gpt-5-nano, Jev) which expose no sampling knobs.** Report the per-model within-1-SE sets from the final
`best.json` as the authoritative statement of which settings are indistinguishable from the best.

---

## 11. Reproduce

```bash
# offline method validation (no key, no cost)
python3 experiments/battery/tune_params.py --self-test

# tuning (writes best.json + tuning.html); key via a chmod-600 file or OPENROUTER_API_KEY
python3 experiments/battery/tune_params.py \
  --models qwen/qwen-2.5-7b-instruct,meta-llama/llama-3.1-8b-instruct,mistralai/mistral-nemo \
  --seams schelling,sugarscape,zi --pop 12 --rounds 8 --probes 30 --concurrency 24 --cap 2 \
  --out experiments/results/tuning/round1 --key-file <keyfile>

# tuned + Jev in-loop rerun (auto-emits distribution.html + ci_plot.html)
scripts/run_battery.sh run --runner inloop --key-dotenv .env \
  --models openai/gpt-5-nano,qwen/qwen-2.5-7b-instruct,meta-llama/llama-3.1-8b-instruct,mistralai/mistral-nemo,typesafe/jev-1.13 \
  --seams schelling,sugarscape,zi --seeds 50 --concurrency 24 --cap 17 \
  --genomes experiments/results/tuning/round1/best.json \
  --out experiments/results/inloop/tuned-jev
```
