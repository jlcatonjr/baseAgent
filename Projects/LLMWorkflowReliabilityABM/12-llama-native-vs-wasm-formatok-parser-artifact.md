# Why llama-3.1-8b Scores Higher on WASM than Native: A Response-Parser Artifact

> **Update 2026-10-01 — see report #16.** The llama figures here (≈ 0.85 on every substrate) come from
> `paid-schelling-llama-v1`, which ran with the backend's earlier default of `temperature=0.7` (see §7). The
> final battery reran llama at temperature 0 (`paid-schelling-llama-t0-rich`), where schelling · informed is
> 0.631. The runs also differ in date, so the cause of the drop is not established. The parser fix stands. The claim that
> `format_ok` is now "genuinely cross-substrate comparable" needs qualifying: hosts sample decisions at
> different rates (report #16 §5, I-3), and the non-llama schelling cells are incomplete on the old parser
> (I-4).

**Project:** LLMWorkflowReliabilityABM — multi-substrate ABM/LLM reliability battery
**Date:** 2026-09-24
**Author:** james@visualknowledge.us (analysis run under Claude)
**Status:** Findings report — audited and revised (see §8); **remediated + verified — see Appendix C** for the v1-strict corrected 12-substrate results.
**Scope:** Schelling seam, rich prompt, paid battery (`paid-schelling-rich` v0 baseline + `paid-schelling-llama-v1` corrected)

---

## 1. Executive summary

The multi-substrate battery measures per-call LLM **`format_ok`** (faithfulness: the fraction of
LLM-invoked decisions that yield a legal in-range index). With the prompt aligned byte-for-byte
across all substrates, four of the five models score ~1.00 on **both** native and WASM. Only
**llama-3.1-8b** shows a large native↔WASM split:

| model | native `format_ok` (n) | wasm `format_ok` (n) |
|---|---|---|
| gpt-5-nano | 1.000 (63) | 1.000 (91) |
| qwen-2.5-7b | 1.000 (78) | 1.000 (49) |
| **llama-3.1-8b** | **0.703 (57)** | **0.999 (63)** |
| mistral-nemo | 0.996 (72) | 0.997 (42) |
| jev-1.13 | 1.000 (72) | 1.000 (29) |

**A response-parser divergence between the hosts is proven, and is sufficient to explain most or all
of the gap — this is a measurement effect, not (on the evidence here) a substrate performance
difference.** llama frequently answers with a chain-of-thought preamble (`"## Step 1: ..."`) instead
of a bare index. The native host treats that as a non-answer and falls back to the rule
(fail-closed, ~0.70). The WASM host's lenient regex extracts the incidental digit inside `"Step 1"`
and records it as a valid decision (inflated ~1.00). The picked value in those cases is the *step
number*, not a decision.

Consequence: **WASM's llama `format_ok` is over-reported; native's is the fail-closed (honest-on-
preambles) number.** This revises the earlier working hypothesis that the residual native↔WASM gap
was "intrinsic to different per-language model implementations." One caveat is carried throughout
(see §5, §7): the controlled probe isolates the *parser* effect but holds llama's output fixed, so it
does not by itself measure whether the two substrates elicit llama's preamble at the *same rate* —
the option count `n` and fraction values are computed independently by each engine, so equal
per-substrate preamble propensity is assumed, not measured. *(Correction 2026-10-02, report #17: "each engine"
holds for native vs host only; the six WASM rows share one engine, the host-side JavaScript simulation.)*

Two independent corollaries fell out of the probe:
- Raising `max_tokens` does **not** fix llama (unlike gpt-5-nano) — it emits the preamble at 8, 64,
  and 256 tokens alike.
- The ABM outcome is unaffected: final segregation ≈ 0.917 on both classes regardless, so the
  corrupted decisions do not distort the *simulation*, only the *LLM measure*.

---

## 2. Background

- Each substrate mediates one per-agent decision through a backend `answer(prompt) → string`. The
  option set is `{0: STAY, 1..n: move to a nearby empty}`, each labelled with its pre-computed
  same-kind fraction (the "rich" prompt).
- The rich prompt text was aligned to be byte-identical across all 12 substrates (verified
  separately), so prompt wording is controlled out as a cause.
- `format_ok` = valid in-range picks ÷ LLM-invoked decisions. For the Schelling seam with a random
  relocation rule, `accuracy ≡ format_ok` in the current instrumentation.

The observed anomaly: llama's `format_ok` is ~0.70 on the five native substrates but ~1.00 on WASM,
uniquely among the five models.

---

## 3. Method

1. **Code trace** of the three response-handling layers: the OpenRouter backend, the native
   host, and the WASM host.
2. **Controlled empirical probe**: the identical rich prompt sent directly to
   `meta-llama/llama-3.1-8b-instruct` via the battery backend, capturing raw completions and
   applying each host's parser to the same strings. Repeated at `max_tokens ∈ {8, 64, 256}`.
3. **Aggregate cross-check** against the live `paid-schelling-rich` results (n reported per cell).

All three layers were read from the running code; the probe used the same backend the battery uses.

---

## 4. Findings

### F1 — The backend returns raw model text, uncleaned
`makeChatBackend.answer()` returns `j.choices[0].message.content` with no integer extraction
(`experiments/battery/openrouter_backend.mjs:87`), wrapped by `mediate()` (`:45-56`) which returns
`""` on a cap/curl/JSON failure. So the caller receives either the model's raw content or `""` — in
neither case a cleaned index. **Each host parses the raw completion itself** — the parsers can and do
diverge.

### F2 — Native and WASM parse the raw text differently
- **Native host** (`experiments/battery/native_augmented_host.mjs:63`):
  `idx = parseInt(String(ans).trim(), 10)` — accepts an integer only at the **start** of the
  (trimmed) reply; a non-digit lead → `NaN` → fallback to rule. (Note: it accepts a *leading* digit
  even with trailing prose — e.g. `"3 because…"` → 3 — so it is fail-closed on preambles, not
  strictly faithful.)
- **WASM host** (`wasm/demo/model-hosts.mjs:192`):
  `String(raw).slice(0,256).match(/-?\d{1,9}/)` — accepts the **first integer anywhere** in the
  first 256 characters.

Both then range-check `idx ∈ [0,n)` and fail-close to the rule otherwise. The only material
difference is *where* the integer may appear.

### F3 — llama emits chain-of-thought preambles that truncate before the index
Direct probe (rich prompt, options 0–3, optimal = 3 at fraction 0.80), `max_tokens=8`:

```
raw="1"                        native=1        wasm=1
raw="## Step 1: We need to"    native=FALLBACK wasm=1
raw="2"                        native=2        wasm=2
raw="0"                        native=0        wasm=0
```

Roughly half of llama's replies begin `"## Step 1: ..."` and are cut off at the token limit before
any index is emitted. qwen, mistral, and gpt-5-nano return a bare integer; jev returns a structured
choice — none trip this.

### F4 — The WASM regex extracts an incidental digit (the artifact)
For `raw="## Step 1: We need to"`, the WASM regex's first match is the **`1` in `"Step 1"`**, so it
records index `1` as a valid decision. That `1` is the step number, not a chosen option. Because
`1 ∈ [0,n)` for every option set with n ≥ 2, this **systematically inflates llama's WASM
`format_ok` toward 1.00**, whereas the native parser correctly rejects the same string.

### F5 — Higher `max_tokens` does not remediate llama
Probe at `max_tokens ∈ {8, 64, 256}` (n=6 each): the `"## Step 1:"` preambles **persist and
lengthen** at every budget rather than resolving into a leading index. The conclusion rests on this
*persistence of the mechanism*, not on the per-setting accept counts (5/6, 4/6, 3/6), which at n=6
are within sampling noise and should not be read as a real downward trend. This is unlike gpt-5-nano,
whose empties at low `max_tokens` *were* fixed by raising it to 2000 — there the index was being
truncated; here llama declines to lead with the index regardless of budget ("reply with ONLY the
integer index" is ignored in favour of reasoning). So more budget does not cure it.

### F6 — Decision quality is low even on llama's clean answers (secondary)
In the probe, none of llama's parseable answers picked the optimal option (highest fraction, index
3): `native_picked_optimal(3) = 0/6` at every `max_tokens`. This concerns *accuracy* (decision
quality), which is distinct from `format_ok` (legality). It is a small sample and, for the Schelling
random-rule seam, "optimal" is defined only by the prompt instruction; treat it as a flag for the
accuracy instrumentation, not a settled result.

### F7 — The ABM outcome is robust; only the LLM measure is corrupted
Final segregation is ≈ 0.918 (native) and ≈ 0.916 (wasm) for llama — indistinguishable, and in line
with every other model. Moving an unhappy agent to *any* empty cell still segregates the grid over
40 ticks, so garbage decisions do not distort the simulation. The corruption is confined to the
LLM faithfulness metric.

---

## 5. Interpretation

The parser divergence (F2) is **proven and is sufficient to produce a large artifact**, and the
earlier conclusion that the residual gap was intrinsic to different per-language model implementations
is **withdrawn**: both classes drive the *same* OpenRouter backend (verified — `runNativeAugmented`
and the WASM `Model.ask` both call `makeChatBackend.answer`), so the model is constant and the
divergence is created *after* the model responds, in the host's string parsing.

Two bounds on the strength of the claim:

- **What the probe licenses.** The probe applies both parsers to *one shared set* of llama outputs,
  which isolates the parser effect but by construction holds llama's output distribution fixed. It
  therefore cannot establish that native and WASM elicit the preamble at the *same rate* in the
  battery. Only the prompt *template* is byte-identical across hosts
  (`native_augmented_host.mjs:42-43` vs `model-hosts.mjs:259-261`); the prompt *content* (`n` and the
  fraction values) is computed independently by each engine, and different content could shift
  llama's preamble propensity. So "produced entirely by F2" is **not** established; "most or all of
  the gap, with per-substrate preamble rate assumed equal" is.
- **An internal-consistency check that strengthens attribution.** WASM llama = 0.999 implies that
  cap-denials, no-empty cells, and no-digit replies are negligible in that run; the native shortfall
  (≈0.30) is therefore almost entirely *leading-non-digit* (preamble) rejections, exactly the class
  F4 describes — not cap/empty noise.

The direction of the artifact matters for how results are read: **WASM over-reports faithfulness for
reasoning-prone replies; native fails closed on them.** Any cross-substrate `format_ok` comparison
that includes llama (or any future model that prefixes prose) is confounded until the parsers are
unified. **The decisive follow-up test** is to apply *both* parsers to the *battery-captured* raw
llama strings from each substrate and show that WASM's excess accepts are step-digit matches; the
current battery does not persist raw completions, so this needs a short instrumented re-run.

---

## 6. Recommendations

1. **Unify all hosts on one strict rule, specified independently** — do *not* make native as lenient
   as WASM, and **do not base it on `run_inloop.clean_answer`**: that function is itself lenient (its
   last resort is `return ints[-1][1]`, `run_inloop.py:68`), so on `"## Step 1: …"` it returns the
   step digit `1` — the *same* artifact as the WASM regex. It must be **replaced**, not mirrored. The
   strict rule to implement in all three paths (`native_augmented_host.mjs`, `model-hosts.mjs`, and
   the python path): after optionally stripping a fenced/`<think>` block, accept an index **only if
   the trimmed reply is exactly an integer, or its first whitespace-delimited token is an integer**;
   otherwise fall back to the rule.
2. **Establish per-cell parser provenance, then recompute/re-run.** The reported table (§1, §4) is
   from the node pool (`paid-schelling-rich`): native cells parsed by `native_augmented_host.mjs`
   (parseInt-leading), WASM cells by `model-hosts.mjs` (regex-anywhere). The **python-native path
   (`run_inloop`, a separate output dir) uses `clean_answer` and will therefore also inflate** llama
   — treat any python-native llama `format_ok` as over-reported until re-parsed. After unification,
   *re-run or re-parse* llama's WASM and python cells.
3. **Treat Rec 2's expected numbers as a hypothesis, not a prediction.** Because the unified strict
   rule ("first token is an integer") is *stricter than current native* (which accepts a leading
   digit with trailing prose), it may shift native and even other-model numbers, not only WASM's.
   Expected direction: WASM llama falls toward native's level; verify empirically rather than assume
   "others stable."
4. **Do not "fix" llama by raising `max_tokens` alone** (F5). If higher llama participation is
   wanted, it needs a prompt/format intervention (e.g. a stop sequence, a decisions-style structured
   endpoint, or a strict "first character must be the digit" instruction), evaluated separately.
5. **Report `format_ok` with the parser rule and version stated**, since the metric is only
   comparable within a fixed parser. Record the parser version alongside `prompt_mode` in each result
   row.
6. **Use native as the reference for fail-closed accounting** — it correctly rejects prose preambles.
   (It is not strictly faithful: it accepts a leading digit followed by prose; the unified rule above
   tightens this.)

---

## 7. Limitations

- The direct probe is small (6–8 completions per setting) and uses one option-set shape (n=4). It
  establishes the *mechanism* decisively (the raw strings and both parsers are shown), but the exact
  preamble rate is estimated, not precisely measured.
- Pooled battery figures are from pass 1 in progress (llama native n=57, wasm n=63); they are
  stable across substrates but not yet the full 25-seed set.
- F6 (decision quality) is under-powered and depends on the accuracy definition for a random-rule
  seam; it is raised as a flag, not a conclusion.
- llama sampling uses `temperature=0.7` (backend default), so the preamble/bare-integer split has a
  stochastic component; the artifact direction is invariant to it, but per-cell rates will vary.

---

## 8. Audit & revisions

This report was drafted, self-audited, then put through an **independent adversarial review** (the
project's `@adversarial` critic, which re-verified every code reference and traced the parser
behaviour against the actual regex/`parseInt`/`clean_answer` semantics). Self-audit changes:

- **Withdrew an overclaim** that native was simply "too strict"; F4 shows the WASM value is *spurious*
  (step-number digit), so the fix is a **strict** unified parser, not a lenient one.
- **Separated `format_ok` from accuracy** — F6 demoted to a caveated secondary observation.
- **Added F7** after confirming segregation parity (metric artifact ≠ simulation artifact).

Changes forced by the independent adversarial review (all verified against source before applying):

- **P1 (critical) — corrected a self-contradiction.** The draft cited `run_inloop.clean_answer` as a
  "stricter extractor" and basis for the unified parser. It is in fact **lenient** (`:68`
  `return ints[-1][1]`) and reproduces the exact step-digit artifact; Rec 1 and Appendix B were
  rewritten to specify the strict rule independently and to mark `clean_answer` for **replacement**.
- **P2 — completed the dichotomy.** "native faithful / WASM inflated" was incomplete: the python path
  (`clean_answer`) also inflates. Added per-cell **parser provenance** (Rec 2) and the prediction that
  python-native llama is over-reported too.
- **P3 — constrained the causal claim.** Softened "produced entirely by F2 / not a substrate
  difference" to "proven and sufficient to explain most or all of the gap," because the parser-
  isolating probe cannot rule out a substrate-dependent *preamble rate* (prompt *content*, not just
  template, differs per engine). Named the decisive follow-up test (§5).
- **P4 — fixed line citations** (`:62→:63`, `:186→:192`) and noted the `mediate()` wrapper in F1.
- **P5 — de-emphasised small-n trend** in F5; the conclusion now rests on preamble persistence, not
  the 5/6→3/6 ratio.
- **P6 — corrected "native reports faithfully"** to "fail-closed on preambles" (native accepts a
  leading digit with trailing prose), and reframed Rec 2's expected numbers as a hypothesis to check.

The adversarial verdict was **CONDITIONAL: mechanism (F1–F4) verified and correct; recommendations
must not be implemented until P1 is corrected** — which this revision does. Claims are grounded in
code (`file:line`) and in the probe/aggregate data reproduced above; no external sources are cited
because the findings are internal to this repository's code and runs.

---

## Appendix A — Probe evidence (raw)

`max_tokens=8`, rich prompt, options 0–3 (optimal = 3):
```
raw="1"                             native=1        wasm=1
raw="## Step 1: The goal is"        native=FALLBACK wasm=1   (wasm matched the "1" in "Step 1")
raw="## Step 1: Identify the ..."   native=FALLBACK wasm=1
raw="2"                             native=2        wasm=2
raw="0"                             native=0        wasm=0
```
`max_tokens=64` → native_ok 4/6; `max_tokens=256` → native_ok 3/6; preambles persist at all sizes.

## Appendix B — Key code references

- `experiments/battery/openrouter_backend.mjs:87` — backend returns raw `message.content`
  (wrapped by `mediate()` at `:45-56`, which returns `""` on failure).
- `experiments/battery/native_augmented_host.mjs:63` — native `parseInt(String(ans).trim(),10)`
  (leading-integer-only).
- `wasm/demo/model-hosts.mjs:192` — WASM `slice(0,256).match(/-?\d{1,9}/)` (first integer anywhere).
- `experiments/battery/run_inloop.py:49-68` `clean_answer()` — **lenient** (strips `<think>` blocks
  but its last resort is `return ints[-1][1]`, `:68`), so it extracts the step digit from a preamble
  just like the WASM regex. It is the python path's parser and must be **replaced**, not used as the
  strict basis.

---

## Appendix C — v1-strict corrected results (2026-09-25)

The strict-parser remediation (`experiments/battery/tests/parse_index_ref.mjs`, wired into the native
host, WASM host, and python `parse_index`/`parse_int_in_range`) was implemented and the affected cells
re-run. Two python-native confounds were resolved to make the 12th substrate comparable:

1. **max_tokens** — `run_inloop` applied a uniform `--max-tokens`; fixed to **per-model** values matching
   the node path (`openrouter_backend.mjs` BATTERY_MODELS): 8 for the instruct models (forces a bare
   index; more budget lets them ramble into prose the strict parser rejects), 2000 for gpt-5-nano.
2. **format_ok denominator** — `run_inloop`'s recorded `format_ok` is diluted by per-run call-cap
   fallbacks (decisions after the budget is spent). The comparable metric (matching the node path's
   `accepted / actual-API-calls`) is obtained by **capturing raw completions and re-parsing** them
   (`experiments/battery/tests/reparse_ab.py`), counting valid picks over actual calls only.

### Corrected `format_ok` — schelling, rich prompt, v1-strict (all 12 substrates comparable)

| language | compile | gpt-5-nano | qwen-2.5-7b | llama-3.1-8b | mistral-nemo | jev-1.13 |
|---|---|---|---|---|---|---|
| python | native | 1.00 | 1.00 | **0.86** | 1.00 | 1.00 |
| python | wasm | 1.00 | 1.00 | **0.84** | 1.00 | 1.00 |
| c | native | 1.00 | 1.00 | **0.85** | 1.00 | 1.00 |
| c | wasm | 1.00 | 1.00 | **0.85** | 1.00 | 1.00 |
| cpp | native | 1.00 | 1.00 | **0.85** | 1.00 | 1.00 |
| cpp | wasm | 1.00 | 1.00 | **0.87** | 1.00 | 1.00 |
| rust | native | 1.00 | 1.00 | **0.85** | 1.00 | 1.00 |
| rust | wasm | 1.00 | 1.00 | **0.85** | 1.00 | 1.00 |
| julia | native | 1.00 | 1.00 | **0.86** | 1.00 | 1.00 |
| julia | wasm | 1.00 | 1.00 | **0.86** | 1.00 | 1.00 |
| endojs | native | 1.00 | 1.00 | **0.86** | 1.00 | 1.00 |
| endojs | wasm | 1.00 | 1.00 | **0.86** | 1.00 | 1.00 |

**Outcome.** The native↔WASM parser artifact is eliminated: **llama-3.1-8b is uniform at ~0.85 across
every language × compile-target** (v0 was native 0.667 / wasm 0.999). *(Correction 2026-10-02, report #17: the
WASM rows are one implementation, the host-side JavaScript simulation, sampled six times; the native rows are
separate implementations.)* The other four models are 1.00
everywhere — the strict rule does not affect clean-integer responders. `format_ok` is now genuinely
cross-substrate comparable. The A/B same-string re-parse (§5) confirmed causality: on identical strings,
v0-wasm/python accept the step-digit that v1 rejects (llama −0.22), with zero delta for the other models.
