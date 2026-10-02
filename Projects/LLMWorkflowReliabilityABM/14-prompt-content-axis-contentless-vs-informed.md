# The Prompt-Content Axis — Contentless vs Informed Decision Prompts

**Project:** LLMWorkflowReliabilityABM · **Date:** 2026-09-28 · **Author:** jlcatonjr@gmail.com (under Claude)
> **Update 2026-10-01 — see report #16.** The node informed dga and sugarscape runs are now complete. The
> hypothesised direction is confirmed on every host path, with confounds stated (sub-type is confounded with
> seam, answer type and an 8-token output cap). The expectation below that the ceiling models are
> regime-invariant does not hold: gpt-5-nano loses 0.125 on role-framed zi. Figures in §4 and §6 are
> superseded by report #16 §4.2. §5.6 (jev invariant at 1.000) is also superseded: jev scores 0.000 on zi ·
> informed, and its scores reflect its adapter, not the model (report #16 §5, I-5).

**Status:** methodology + evaluation-framework decision. The framework decision is firm; the empirical
"direction-dependent" finding is **preliminary and awaiting same-path confirmation** (see §4, §9).
**Written for:** the research team deciding how to evaluate battery results and structure future work.

---

## 1. Summary

Resolving the node-vs-python prompt divergence surfaced a decision worth making deliberately: **the
battery should measure each seam under two prompt regimes.** We name them:

- **Bare-count (contentless).** The model sees only the *number* of legal options:
  `"Choose one of N legal options; reply ONLY an integer index in [0,N-1]."` No option is described.
- **Informed (node-up).** The model sees the real, python-native decision — each option's data
  (`sugar=.. spice=.. distance=..`) for the movement seams, or the role-framed market state
  (`You are a seller in a continuous double auction … integer between {lo} and {hi}`) for zi.

**Framework decision (firm):** keep both regimes as a standing axis, report `format_ok` under each, and
where the two are measured **on the same path** report their difference. This is cheap — the bare-count
data for zi and dga already exists — and it preserves a decomposition (format-instruction-following vs
format-following-on-the-real-task) that a single regime cannot give.

**Empirical finding (PRELIMINARY):** on the one seam with same-path node data for both regimes (zi),
the role-framed informed prompt **lowers** llama's `format_ok` (0.57 → ~0.36, 6 cells so far). We
*hypothesize* the effect reverses for the neutral-descriptive seams (dga/sugarscape), where explicit
numbered options may *aid* compliance — but **this is not yet measured on the node path** and must not
be reported as established (see §4). Ceiling models (gpt/qwen/mistral) and the structured endpoint
(jev) are regime-invariant; the entire effect lives in the one format-sensitive model.

## 2. Where this came from

The 12-substrate battery drives four ABMs across 11 "node" substrates (a JS/native/WASM harness) plus
one "python-native" substrate (the real Python models). For **schelling**, both paths had long used a
byte-identical described prompt (report #12). For **zi/dga/sugarscape**, they had **diverged**: the
node ports emitted a contentless `ASK n` (bare count), while the Python models emitted the full,
described/role-framed prompt. So node and python were measuring *different tasks* for three of four
seams — invisible until the seam battery ran.

We conformed the node path **up** to the Python reference (informed prompts, all 11 substrates; commits
`dea4886` zi, `e8c49d0` dga, `7cc9781` sugarscape). That fixes cross-substrate comparability of the
*informed* measurement. It would also have discarded the bare-count form, which we now keep on purpose.

## 3. What each regime measures — and the limits of each

| | Bare-count (contentless) | Informed (node-up) |
|---|---|---|
| **Question** | "Can the model emit a valid, in-range integer on command?" | "Can it emit a valid choice while doing the *real* framed decision?" |
| **Cross-seam comparability** | high — identical prompt shape every seam | low — the prompt differs per seam (price range vs described list) |
| **Known confounds** | the bare-count prompt is itself unusual (choose "blindly"); see caveat | decision difficulty, domain framing, safety refusals |
| **Role** | uniform format-ability **reference** across seams | realistic, task-grounded measurement |

**Caveat on "contentless = pure format ability" (do not overclaim).** If the bare-count prompt were a
clean, confound-free floor, llama would score ~1.0 on it. It scores **~0.57** (zi) / **~0.51** (dga) —
because llama still emits chain-of-thought/prose on a contentless prompt (the same preamble mechanism as
report #12 §F3). A "choose one of N with nothing to choose on" instruction is plausibly
out-of-distribution and may elicit its *own* "why pick blindly?" prose. So the bare-count regime is a
**useful uniform reference, not a pure-ability ground truth**; it measures response to a specific,
minimal prompt, which is why we call it "bare-count" rather than "the format floor."

`format_ok` (valid in-range picks ÷ backend calls, cap-denials excluded) is computed identically in both
regimes on the node path — so a **same-path** node contentless-vs-informed comparison is a clean A/B on
prompt content. A node-vs-python comparison is **not** (different path, 11 substrates vs 1, and the
python live metric uses a different denominator — see §4).

## 4. Findings — same-path only, with provenance

Numbers are pooled llama `format_ok`, temperature 0, v1-strict. **We report only same-path comparisons
as findings; cross-path figures are labeled as such and treated as hypotheses.**

| seam | bare-count (node) | informed (node) | informed (python, offline reparse) |
|---|---:|---:|---:|
| zi | **0.57** (n=275, complete) | **~0.36** (n=6, PRELIMINARY) | ~0.25 (unpersisted) |
| dga | **0.515** (n=275, complete) | **not yet run** | ~1.00 (unpersisted) |
| sugarscape | 0.69 (n=23, partial) | **not yet run** | pending |

**What we can say (same-path node):**
- **zi: the role-framed informed prompt lowers llama's format_ok** (0.57 → ~0.36). Even preliminary
  (6 informed cells), the direction is consistent with the mechanism observed in the captures: on the
  "you are a seller in a continuous double auction" frame llama emits prose and **refuses**
  ("I cannot participate in illegal activities"). This is the one directionally-supported leg.

**What we CANNOT yet say (no same-path data):**
- **dga/sugarscape direction is unmeasured on the node path.** `paid-dga-nodeup` and
  `paid-sugarscape-nodeup` do not exist yet. The attractive "content *helps* on the neutral-described
  seams" story rests entirely on the **python** figures (dga informed ~1.00), which differ from node in
  path, substrate coverage (1 vs 11), and metric construction. It is a **hypothesis to confirm**, not a
  result. (Note the python informed zi node run already came in at ~0.36, materially above the ~0.25
  python figure — direct evidence that node ≠ python here, and a caution against trusting the cross-path
  dga ~1.00.)

**The "direction-dependent content-sensitivity" claim is therefore a hypothesis**, supported on the zi
leg and unconfirmed on the dga/sugarscape leg until the queued node informed runs land. It will be
promoted to a finding only when both legs are same-path.

## 5. Evaluation framework — integrating both forms

1. **Report `format_ok` per (seam × model × regime)** — both regimes are first-class columns.
2. **Report the delta `Δ = informed − contentless` only when both are same-path (node).** Cross-path
   deltas are not published. Tag each seam's informed prompt with its **framing style**
   (`neutral-descriptive` for dga/sugarscape; `role-framed` for zi) so a confirmed Δ is interpretable.
3. **Bare-count is the cross-seam reference; informed is the realistic measure.** Never mix them in one
   cross-seam claim, and never call bare-count a "pure ability floor" (see §3 caveat).
4. **`accuracy` (sugarscape Rule-M) is informed-regime only** — undefined under bare-count (nothing to
   be optimal about); report null there, never a number.
5. **Record the regime in the data.** Currently both `paid-zi-v1` (bare-count) and `paid-zi-nodeup`
   (informed) carry `prompt_mode:"rich"` — regime is recoverable only from the directory name, which
   violates traceability (CLAUDE.md rule 1). Add a real `prompt_regime` field (`contentless`/`informed`)
   to every run row before this axis becomes canonical (done for future runs; see §7.1).
6. **jev is the invariant control in both regimes** (structured endpoint → 1.000 by construction).

## 6. Data status

| seam | bare-count | informed (node) | informed (python ref) |
|---|---|---|---|
| schelling | = minimal arm (done) | = rich arm (done) | done |
| zi | done (`paid-zi-v1`, 1375) | running (`paid-zi-nodeup`, 6+) | offline reparse (unpersisted) |
| dga | done (`paid-dga-v1`, 1375) | queued (`paid-dga-nodeup`) | offline reparse (unpersisted) |
| sugarscape | partial (`paid-sugarscape-v1`, 134) | queued (`paid-sugarscape-nodeup`) | pending one pass |

Gaps: (a) node informed dga + sugarscape (queued, `bo7f4xrlf`); (b) bare-count sugarscape completion;
(c) the python informed reparse numbers are **not persisted** — they must be written as committed
artifacts (with the denominator defined) or not cited.

## 7. Future work (structured, ordered)

1. **Prompt-regime toggle + `prompt_regime` field.** A `contentless` switch so either regime is runnable
   on demand from one codebase, and every row records which regime produced it. For the
   *described-index* seams (dga, sugarscape) this is host-level with no guest recompiles (the host builds
   the bare-count prompt from `N` and ignores the emitted features; a native port still gets an index, a WASM
   guest gets an action string, report #17). For
   zi it also toggles value-vs-index answer handling.
2. **Confirm the direction hypothesis same-path.** Once the node informed dga/sugarscape runs land,
   recompute the node contentless-vs-informed delta for all three seams. Only then publish (or retract)
   "direction-dependent content-sensitivity."
3. **Persist the python reparse outputs** (the ~1.00 / ~0.25 figures) as committed artifacts with an
   explicit denominator, or drop them from all reporting.
4. **Complete bare-count sugarscape** (first use of the toggle) so all three seams carry both arms
   (~1,241 cells, ~$15, ~15 h).
5. **Wire `accuracy` on the node path** for the informed sugarscape seam — Rule-M agreement is now
   computable on node (options visible); extend the one meaningful accuracy signal from 1 substrate to 12.
6. **Framing-style sub-study.** Hold the seam fixed and vary only framing (neutral list vs role-play vs
   de-roled paraphrase) to isolate the refusal/prose penalty from decision difficulty. llama-only,
   highest information-per-dollar; also quantifies the "~refusals" rate, which is currently anecdotal.
7. **Generalize the axis** — every future seam ships with a bare-count control and an informed form.

## 8. Recommendation

Adopt the two-regime framework as a **cheap, preserved option**: retain the bare-count form as the
uniform cross-seam reference and the informed form as the realistic measurement, report both, and record
the regime per row. Treat the **direction-dependent content-sensitivity** result as a **hypothesis**
supported only on zi so far; confirm it same-path (node informed dga/sugarscape) before publishing.
python-native remains the informed reference and is unchanged throughout.

## 9. Adversarial audit log (2026-09-28)

This report was revised after an adversarial audit against the on-disk data. Accepted findings:

- **Cross-path conflation (load-bearing).** The draft headlined llama informed numbers from the
  **python** path against **node** bare-count numbers, and asserted "all numbers are node path" — false.
  Two of four informed cells were python. **Fix:** §4 now reports same-path node figures as the only
  findings; python figures are labeled cross-path hypotheses.
- **dga direction unmeasured.** `paid-dga-nodeup` does not exist; the 0.51→~1.00 "content helps" leg was
  entirely node-vs-python. **Fix:** downgraded to hypothesis pending the node run.
- **zi figure cherry-picked.** The node informed zi run (persisted, ~0.36) contradicts the python ~0.25
  the draft headlined. **Fix:** zi direction now stated with the node figure (0.57→~0.36) as primary.
- **"Contentless = no confounds / pure ability" self-refuting** (llama scores ~0.54–0.57, not ~1.0).
  **Fix:** renamed "bare-count regime"; §3 adds the OOD-prompt caveat.
- **Regime not recorded** (both dirs tagged `prompt_mode:"rich"`). **Fix:** §5.5 + §7.1 mandate a
  `prompt_regime` field; implemented for future runs.
- **Unpersisted reparse + anecdotal refusal rate.** **Fix:** §6/§7.3/§7.6 require persistence and a
  measured refusal rate before citation.

The framework decision (keep both regimes) was cleared; the empirical finding was gated to same-path
confirmation.
