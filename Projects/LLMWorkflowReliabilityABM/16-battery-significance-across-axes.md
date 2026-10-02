# The Two-Regime LLM Battery: What It Established, Axis by Axis

**Project:** LLMWorkflowReliabilityABM · **Date:** 2026-10-02 (v2; v1 2026-10-01) · **Author:** jlcatonjr@gmail.com (analysis under Claude)
**Status:** findings report, **v2**. v1 was audited and revised (§10). v2 incorporates the reruns of failed and
errant cells set out in Appendix A, which also gives every figure that changed from v1.
**Written for:** the research team, including Kevin and John, deciding what the battery licenses us to claim
about LLM-augmented agents in baseAgent and what must be fixed before the next round.
**Data:** every number below is recomputed from per-cell results by
`experiments/battery/battery_significance.py` and stored in
`Projects/LLMWorkflowReliabilityABM/data/battery-significance-analysis.json`. The script uses the same source
runs, dedupe rule and usability rule as the dashboard aggregator. An independent auditor reproduced the
headline figures from the raw files with separate code.

---

## 1. Summary

The battery is complete. All eight seam × regime blocks hold the full design: **11,000 cells**
(4 agent-based models × 2 prompt regimes × 5 models × 11 substrates × 25 seeds) and **4.39 million LLM
decisions**. Recorded spend on these cells is **$189.38**. That is an undercount of about $10, because one
model's cost was not recorded on older runs (§4.5).

v1 of this report found six integrity problems (§5) and a temperature error (§2.1). v2 reruns repaired the
problems that reruns can repair (I-1, I-4 and the temperature error; Appendix A), and **no headline finding
changed**: no affected rate moved by more than 0.0032.

The battery measures one thing: **format faithfulness** (`format_ok`), the share of an LLM's answers to an
agent's decision that are legal answers the simulation can act on. It does not measure whether a decision was
a good one (§7).

What it shows, in order of confidence:

1. **The informed prompt's sub-type moves format faithfulness more than anything else we varied.** Replacing
   the bare "pick an index" prompt with the informed prompt raises llama-3.1-8b's faithfulness by about
   **0.46–0.48** on the two seams that describe each option neutrally, and lowers it by **0.29** on the seam
   that casts the model in a role and asks for an open number. The role-framed prompt lowers every chat
   model; the neutral described prompts raise the two weaker ones. For llama the direction is the same on
   every one of the 11 substrates (§4.2). This confirms the direction report #14 hypothesised, but the design cannot separate framing from
   answer type, seam or a short output cap (§4.2).
2. **Model choice dominates reliability and cost.** qwen-2.5-7b and mistral-nemo are at or above 0.959
   in every block, and at or near 1.00 outside role-framed zi and (for mistral) dga; llama-3.1-8b ranges from 0.28 to 1.00 depending on the prompt;
   gpt-5-nano costs about 20–130 times as much per decision as the other chat models (§4.1, §4.5).
3. **On the one seam whose ports are demonstrably equivalent, no substrate effect was detected.** On
   sugarscape, a shift of 0.06 for llama or 0.02 for gpt on any single substrate would almost certainly
   have been found (a 0.04 llama shift 85% of the time), and none was. Elsewhere the substrate comparison is confounded (§4.4).

What it does **not** show, and why (§5): cross-substrate comparisons on **dga** (the ports run different
simulations) and on **zi** (hosts offer the LLM different decision states); and any result from jev-1.13,
whose adapter guarantees its format score by construction. It also corrects a claim made informally during the
run, that substrate was "invariant". That claim came from tables averaged across models, and the averaging
concealed both real differences and real data problems.

## 2. What the battery is

### 2.1 Design

| axis | levels | notes |
|---|---|---|
| **seam** (the decision handed to the LLM) | schelling (relocation), zi (zero-intelligence double-auction price), dga (resource-gathering move), sugarscape (resource move) | 40 ticks per run |
| **prompt regime** | *contentless*: "Choose one of N legal options; reply ONLY an integer index"; *informed*: the real decision, as the Python reference model words it | each seam has exactly **one** informed sub-type: **directive described-index** (schelling), **neutral described-index** (dga, sugarscape), **role-framed open value** (zi) — report #14 |
| **model** | gpt-5-nano, qwen-2.5-7b-instruct, llama-3.1-8b-instruct, mistral-nemo, jev-1.13 | via OpenRouter, no provider pinned; jev is a structured-decision endpoint (§5, I-5) |
| **language** | python, c, cpp, rust, julia, endojs | |
| **tooling** | native, WASM | python has no node-native substrate; the Python reference path is analysed separately and excluded here |

A cell is one (seam, regime, model, substrate, seed) run: **11 substrates × 5 models × 25 seeds = 1,375
cells per block.** Each cell offers the LLM at most **400** decisions; after that the agent's rule decides.
If a run makes fewer than 400 decisions in total, the LLM is offered all of them. This happens with the clean
models on schelling's native host in the informed regime, where 241 of their 500 cells end after 339–399 decisions.

Two settings matter for interpretation:
- **Output cap.** The instruct models (qwen, llama, mistral) may return at most **8 tokens**; gpt-5-nano, a
  reasoning model, gets 2,000. A reply that opens with prose is cut off before it reaches the answer.
- **Temperature (erratum in v1; resolved in v2).** Every chat request in the data analysed here was sent
  with `temperature: 0`.
  - v1 wrongly said this held throughout. The backend default was 0.7 until 2026-09-26, so qwen and mistral
    had run at 0.7 in both schelling blocks.
  - Those cells were rerun at temperature 0 (Appendix A).
  - gpt-5-nano accepts no temperature parameter, and jev's endpoint sends none, so the parameter does not
    apply to them.
  - No row records the temperature a provider actually applied. Providers were not pinned, so routing could
    vary within a run.

### 2.2 The metric and the statistics

`format_ok = valid in-range answers ÷ LLM calls that reached a provider`. Calls refused by the spending cap
and calls that failed at the provider are **excluded from numerator and denominator alike**: the ledger counts
a call only on a successful response (`ledger.note` in `openrouter_backend.mjs`; `llmc = ledger.calls` in
`paid_cell.mjs`). An HTTP 200 reply with empty content counts, as a failure. This mattered in practice:
during the run OpenRouter's only provider for qwen returned HTTP 404 for about four hours, and none of those
failures entered qwen's rate.

Rates are pooled per call. 95% intervals are percentile bootstraps over **cells** (2,000 resamples), since
calls within a cell share a world and seed; resampling by seed instead gives nearly identical intervals.
Axis effects are tested with permutation tests on cell-level `format_ok` (2,000 permutations), with
Benjamini–Hochberg correction within each family of tests. With 2,000 permutations the smallest attainable p
is 1/2,001 ≈ 0.0005; results at that floor are reported as "p at the floor".

**These intervals are conditional.** They describe variation across seeds and substrates within one snapshot
of each model, one provider route and the opening 400 decisions of each run. They do not include model-version
drift, provider changes or differences between run dates; the contentless and informed runs were made on
different days. Their tightness reflects many cells, not a guarantee that the rates would recur.

### 2.3 Data provenance

| seam · regime | source run(s) | parser | code version |
|---|---|---|---|
| schelling · contentless | `paid-schelling-llama-t0-minimal` (llama), `paid-schelling-clean-minimal-t0` (qwen, mistral; v2 rerun), `paid-schelling-clean-minimal-v1` (gpt, jev) | v1-strict | |
| schelling · informed | `paid-schelling-llama-t0-rich` (llama), `paid-schelling-clean-rich-t0` (others; v2 rerun) | v1-strict | |
| zi / dga · contentless | `paid-zi-v1`, `paid-dga-v1` | v1-strict | **earlier ports** emitting a bare `ASK n`; no regime stamp |
| zi / dga · informed | `paid-zi-nodeup`, `paid-dga-nodeup` | v1-strict | node-up ports (report #14) |
| sugarscape · contentless / informed | `paid-sugarscape-contentless`, `paid-sugarscape-nodeup` | v1-strict | node-up ports, contentless by override; julia-wasm contentless rerun after the I-1 fix (`27f7c24`) |

## 3. Did it succeed?

**As an experiment, yes.** All eight seam × regime blocks are complete at 1,375 cells. That count was reached
after the v2 reruns, which replaced or filled 1,779 cells (Appendix A). The prompt-regime question report #14
left open now has data in all four seams, on the same host paths and ports in both regimes, although for zi and
dga the contentless data come from an earlier version of those ports.

**As infrastructure, it held up under real failures**, and the failures are part of what it showed:

- A resume crashed when a results file outgrew Node's string limit; the file was repaired and the runner
  moved to capture-free output.
- A provider rate limit (HTTP 429) on qwen at 28 concurrent workers was caught by an active probe before it
  became a block; concurrency was held at 20 thereafter without recurrence.
- During the four-hour qwen outage, no failed call entered the measurement, and the resume logic (which
  treats a cell with zero accepted answers as unfinished) re-ran the 39 cells that got no answers at all.
  Four qwen cells cut short by the outage (13–232 calls instead of 400) were rerun in v2.
- Scattered qwen provider failures continued at a low rate. In v2 every cell that lost more than 5% of its
  possible calls was rerun (12 cells); cells losing 5% or less were kept, since failed calls are excluded from
  the rate.
- A crash-and-resume left 157 duplicate zi rows; the aggregator keeps one row per (substrate, model, seed),
  and the completed blocks re-verified identical afterwards.

**As a test of substrates, only partly.** The analysis found the problems set out in §5. The reruns repaired
I-1 and I-4. I-2 and I-3 are properties of the ports and hosts, which a rerun cannot change, and they still
limit what can be said about language and tooling.

## 4. Results by axis

### 4.1 Model

Pooled `format_ok` with 95% bootstrap intervals. jev is shown for completeness only (§5, I-5).

| seam · regime | gpt-5-nano | qwen-2.5-7b | llama-3.1-8b | mistral-nemo | jev-1.13 |
|---|---|---|---|---|---|
| schelling · contentless | 0.984 [0.984, 0.985] | 1.000 | 0.591 [0.586, 0.597] | 1.000 | (1.000) |
| schelling · informed | 1.000 | 1.000 | 0.631 [0.625, 0.637] | 1.000 | (1.000) |
| zi · contentless | 0.999 | 1.000 | 0.570 [0.565, 0.575] | 1.000 | (1.000) |
| zi · informed | 0.874 [0.872, 0.877] | 0.980 [0.978, 0.982] | **0.280** [0.271, 0.289] | 0.979 [0.977, 0.980] | (0.000) |
| dga · contentless | 0.936 [0.931, 0.942] | 1.000 | 0.515 [0.511, 0.519] | 1.000 | (1.000) |
| dga · informed | 0.995 [0.994, 0.995] | 1.000 | **0.991** [0.990, 0.993] | 0.959 [0.955, 0.963] | (1.000) |
| sugarscape · contentless | 0.962 [0.961, 0.963] | 1.000 | 0.540 [0.534, 0.546] | 1.000 | (1.000) |
| sugarscape · informed | 0.995 [0.994, 0.995] | 1.000 | **1.000** | 0.984 [0.983, 0.985] | (1.000) |

**Three tiers emerge among the chat models.**
- **qwen-2.5-7b and mistral-nemo** are at or above 0.959 everywhere. Their weak spots are role-framed zi (0.98)
  and, for mistral, dga · informed (0.96).
- **gpt-5-nano** is at or above 0.936 everywhere except role-framed zi (0.874). There are no captures from the
  node-path zi runs, so it is not known whether its zi failures are out-of-range prices or empty replies.
- **llama-3.1-8b** is the only format-sensitive model: 0.52–0.59 on every contentless prompt, 0.63 on the
  directive schelling prompt, 0.28 on role-framed zi, and 0.99–1.00 on the neutral described prompts.
  Report #12 recorded about 0.85 on schelling · informed in an earlier run whose backend default was
  temperature 0.7, against 0.631 here at temperature 0. The drop coincides with the temperature change, but
  the runs also differ in date, and no row records the temperature applied, so the cause is not established.

llama's failures are spread across cells rather than concentrated in a few bad runs. On zi · informed no cell
is perfect and the middle half of cells lie between 0.23 and 0.32; on dga · informed 62% of cells are perfect
and the middle half lie between 0.98 and 1.00.

### 4.2 Prompt regime

Report #14 proposed, but could not confirm, that describing the options helps on neutral described seams and
hurts on role-framed ones. Differences (informed − contentless), with 95% intervals:

| seam (informed sub-type) | gpt-5-nano | qwen-2.5-7b | llama-3.1-8b | mistral-nemo |
|---|---|---|---|---|
| schelling (directive described-index) | +0.016 [0.015, 0.016] | 0.000 (p = 1.0) | +0.040 [0.032, 0.048] | 0.000 (p = 1.0) |
| zi (role-framed open value) | **−0.125** [−0.127, −0.122] | −0.020 [−0.022, −0.019] | **−0.291** [−0.301, −0.280] | −0.021 [−0.023, −0.020] |
| dga (neutral described-index) | +0.058 [0.053, 0.064] | 0.000 (q = 0.09) | **+0.476** [0.471, 0.480] | −0.041 [−0.045, −0.037] |
| sugarscape (neutral described-index) | +0.033 [0.032, 0.034] | 0.000 (q = 0.09) | **+0.460** [0.453, 0.466] | −0.016 [−0.017, −0.015] |

Entries without a p or q value are at the permutation floor (p ≈ 0.0005, q < 0.001).

**What this supports.**
- **The direction tracks the informed sub-type.** The two neutral described-index seams raise the two weaker
  models (llama by +0.46 to +0.48; gpt by +0.03 to +0.06). The role-framed open-value seam lowers every chat
  model. The directive described-index seam (schelling) barely moves anyone: llama gains only +0.04, so
  "describing the options" is not by itself what helps llama.
- **The ceiling models are not regime-invariant**, contrary to report #14's expectation: gpt loses 12.5
  points on role-framed zi, and mistral loses 1.6–4.1 points on the neutral described seams.
- **The direction is the same on every individual substrate for llama**: negative on all 11 for zi and
  positive on all 11 for dga and for sugarscape. The same holds for gpt on zi (all 11 negative) and on
  sugarscape (all 11 positive), and for mistral on sugarscape (all 11 negative). It also holds on every host path. Each port is compared only with itself across
  regimes, so the difference can be computed within each host. llama on zi: −0.28 / −0.29 / −0.33 (native / WASM /
  julia-wasm host); on dga +0.46 / +0.49 / +0.49; on sugarscape +0.46 / +0.45 / +0.48. gpt on zi: −0.13 / −0.12 /
  −0.13. Because the dga ports run different simulations (§5, I-2), agreement on dga is robustness across
  different decision problems, not replication; the dga magnitudes do differ by host for gpt (+0.10 native
  against +0.03 WASM) and mistral (−0.006 against −0.075).

**What this does not support.** The design varies prompt sub-type, seam and answer type together: each seam
has one informed sub-type, and on zi the informed prompt also changes the task from picking an index in
[0, n) to stating a price in [lo, hi], parsed differently. Two further confounds apply. The 8-token output
cap means a llama reply that opens with a role-play sentence is cut off before the number, so part of the zi
drop may be truncation rather than framing (report #12 found that raising the cap did not fix llama's
preambles on schelling, but zi was not tested). And for zi and dga the contentless data come from earlier
versions of the ports. The claim this battery licenses is therefore: **for these seams, as implemented, the
informed prompt's sub-type determines the direction of the effect; which feature of the sub-type is
responsible is open.** The framing sub-study proposed in report #14 §7.6 is the test.

### 4.3 Seam

Only the contentless regime asks the same question on every seam. Under it, qwen and mistral score 1.000 on
every seam, gpt dips to 0.94 on dga, and llama stays in a narrow band (0.52–0.59): the seams are about
equally easy.

Under the informed regime the ordering depends on the model, and the clearest pattern is a single one: **the
role-framed zi seam is the hardest for every chat model.** Beyond that, gpt and mistral do best on schelling
(1.000 for both) and slightly worse on dga and sugarscape, while llama does best on dga and sugarscape (0.99,
1.00), much worse on schelling (0.63) and worst on zi (0.28). Seam differences under the informed regime are
not separable from sub-type differences, because each seam has only one informed sub-type.

### 4.4 Substrate: language × tooling × host path

**What the LLM sees.** The model is never told which substrate it is running on. A substrate can affect
`format_ok` only through the decision states and prompts its port hands the model. At temperature 0,
equivalent ports should produce identical prompts and near-identical answers. A substrate difference in this
battery is therefore first of all **evidence about the ports**, and that is how the problems in §5 were found.

**The substrate axis has three host paths**, which the substrate labels do not show. `paid_cell.mjs` routes:

| host path | substrates | mechanism |
|---|---|---|
| WASM host (`model-hosts.mjs`) | python-, c-, cpp-, rust-, endojs-wasm | in-process, transpiled guests |
| julia-wasm host (`julia_wasm_host.mjs`) | julia-wasm | its own host |
| native host (`native_augmented_host.mjs`) | c-, cpp-, rust-, julia-, endojs-native | separate process over stdio |

"Native vs WASM" in this battery therefore compares compilation target and host path at the same time.
Whether the ports are equivalent, using qwen (near-ceiling, near-noiseless) as the probe:

| seam | ABM outcome across 11 substrates | decisions per cell |
|---|---|---|
| sugarscape | equivalent (252.6–257.4) | equivalent (12,011–12,180) |
| schelling | equivalent (segregation ≈ 0.9) | **differs**: native host roughly 420–1,010 depending on model and regime; WASM and julia-wasm hosts 28,800 |
| zi | close (native 103.5–104.3, WASM 102.4–106.3) | **differs**: native host ≈ 146,000; WASM hosts 1,600 |
| dga | **differs by an order of magnitude**: compiled native 114–120, WASM 1,574–1,668, endojs-native ≈ 60, julia-wasm 42–47 | **differs**: 2,944–30,320 |

Since each cell offers the LLM only its **first 400** decisions, a host that asks 146,000 times exposes the
model to the first 0.3% of a zi run, while one that asks 1,600 times exposes it to the first 25%. Even where
the outcome agrees, the LLM answers different questions on different hosts.

**The clean comparison.** Sugarscape is the only seam where both the outcome and the decision count match on
all eleven ports. There, with the corrected julia-wasm cells included:
- llama's substrate range is 0.031 (permutation p = 0.16) and gpt's 0.005 (p = 0.78); the tooling tests
  (native vs WASM) are not significant for any model, in either regime;
- a power simulation on the actual cells shows that a shift of **0.06 or more for llama, or 0.02 or more for
  gpt,** on any single substrate would have been detected with near certainty (a 0.04 llama shift 85% of the
  time);
- qwen, mistral and jev sit at the 1.00 ceiling on every substrate and cannot show an effect either way.

So: **on sugarscape, no substrate shift larger than about 0.06 (llama) or 0.02 (gpt) exists.** Given the
point above about what the model sees, this mostly confirms that the sugarscape ports are equivalent. It is
evidence for one seam, not a general result about languages or runtimes.

**The confounded comparisons.** On zi and dga there are statistically detectable substrate differences after
correction — up to 0.08 for llama on zi · informed (0.232–0.313), 0.12 for gpt on dga · contentless
(0.873–0.996) and 0.079 for mistral on dga · informed (0.921–1.000). These cannot be attributed to language or
compilation target, because the hosts present different decision states (zi) or run different simulations
(dga). For the same reason, llama's lack of a substrate effect on schelling (range 0.036, q = 0.51) is not
clean evidence either: schelling's decision counts also differ by host (I-3).

### 4.5 Cost and tokens

Recorded cost on the analysed cells (2,200 per model):

| model | decisions | recorded cost | cost per 1,000 decisions |
|---|---:|---:|---:|
| gpt-5-nano | 878,900 | $166.85 | $0.190 |
| qwen-2.5-7b | 878,961 | $8.71 | $0.0099 |
| llama-3.1-8b | 880,000 | $3.58 | $0.0041 |
| mistral-nemo | 878,224 | $1.33 | $0.0015 |
| jev-1.13 | 878,549 | $8.92 recorded | **$0.021** on the cells with recorded cost |

**jev's cost is under-recorded.** 1,139 of its 2,200 cells, all from runs before the jev reader was fixed
(`jevAccounting` in `openrouter_backend.mjs`), logged $0. On the cells that did record cost, jev runs about
$0.021 per 1,000 decisions, roughly twice qwen's rate. Imputing that rate adds about $10, bringing the total
to about $199. gpt-5-nano's share of spend is then about 84%, rather than the 88% the recorded figures suggest.

gpt-5-nano costs about **19× qwen, 47× llama, 126× mistral and 9× jev** per decision. That premium buys
nothing in format faithfulness: gpt is never above qwen, and is below both qwen and mistral on zi. It beats
mistral on the informed dga and sugarscape seams, but mistral costs less than a hundredth as much. gpt's cost
depends on how much it reasons, which the battery left at the provider default.

Token use per instrumented cell (runs from 2026-09-28 on, including the v2 reruns) averaged about 252,000 for
gpt against 36,000–45,000 for the instruct models. No input came near a context limit: the largest observed chat prompt (361
tokens, dga · informed on a WASM host) uses 1.1% of the smallest window, qwen's 32,768. This supersedes the
0.46% ceiling in report #15, which was measured on representative prompts before the WASM dga prompts
existed. jev, which has no chat context window, is excluded from this comparison; its inputs reached 1,154
tokens.

## 5. Integrity findings

These came out of the analysis for v1 of this report. Each is backed by the per-cell data and the code path
cited, and each was independently confirmed by the numeric audit. **Status in v2:** I-1 and I-4 are resolved
by reruns (Appendix A); I-2 and I-3 remain, because they are properties of the ports and hosts; I-5 and I-6
are interpretive.

**I-1. julia-wasm ignored the contentless regime (125 cells). Resolved in v2.** `paid_cell.mjs` calls
`runJuliaWasm(SEAM, SEED, TICKS, backend, { promptMode })` without `contentless`, and `julia_wasm_host.mjs`
does not accept the option. Every julia-wasm cell in `paid-sugarscape-contentless` therefore received the
informed prompt: their mean prompt is the informed size (qwen tokenizer: 164 tokens against 49 on every other
substrate; llama 144 against 32; gpt 137 against 25). This produced llama's apparent 1.00 on julia-wasm,
against 0.52–0.55 elsewhere, and inflated llama's pooled contentless rate in v1 from 0.542 to 0.583. The zi and dga
contentless runs predate the override and are unaffected: julia-wasm there behaves like every other substrate.

*Resolution.* The fix forwards `contentless` through to the julia-wasm host (`27f7c24`). A one-cell smoke test
confirmed the contentless prompt (49 tokens). The 125 cells were quarantined and rerun. A julia-native bridge
rerun on the same date reproduced the old julia-native rates for every model, so mixing run dates in this
block introduces no detectable drift. The rerun julia-wasm cells now score llama 0.523, in line with the
other substrates.

**I-2. The dga ports are not the same simulation.** Under qwen the dga outcome splits into four clusters that
follow host and guest: compiled native ports (114–120), WASM ports (1,574–1,668), endojs-native (≈ 60) and
julia-wasm (42–47). The informed prompt also differs in size, about 90 tokens on compiled native against about
213 on WASM (qwen tokenizer), consistent with the ports offering different numbers of options.
Cross-substrate dga comparisons compare different models of the world.

**I-3. Hosts sample decisions at different granularities.** The native host asks about ninety times more
often than the WASM host on zi, and about 20 to 76 times less often on schelling. On schelling the native
count also varies with model and regime (per-substrate means of about 380 to 1,420). Combined with the 400-decision cap,
the LLM sees different phases of the run on different hosts.

**I-4. Schelling · informed was incomplete and partly on the old parser. Resolved in v2:** the four non-llama
models were rerun at temperature 0 on the strict parser with full coverage (1,100 cells). Their rates did not
change materially (Appendix A). The v1 description follows. The four non-llama models came from
`paid-schelling-rich`, which predates the strict v1 parser and does not cover all substrates:
- qwen and mistral have no cells on c-, cpp-, rust- or python-wasm;
- jev has none on c-, rust-, python- or endojs-wasm and only 13 on cpp-wasm;
- gpt has 14, 18 and 26 cells on python-, endojs- and c-wasm.

The block's seeds also ran past 24, and 372 of its cells had fewer than 400 LLM calls: 138 at the call caps of 200
or 300 used in that run, the rest native-host runs that ended early. Report #12 showed
that the parser change matters only for models that emit preambles, which these four do not, so their rates
are unlikely to change. But the dashboard's per-substrate averages for this block mix different sets of models
on different substrates, which produced the apparent ten-point WASM dip there.

**I-5. jev's format score is guaranteed by construction.** The jev adapter (`makeJevBackend`) builds its
choice question from `"N: description"` lines in the prompt, and jev can only return one of those keys. On
contentless prompts there are no such lines, so the adapter supplies a single option, `{"0": "default"}`, and
jev always answers 0, which is always a legal index. On described-index prompts it returns one of the listed
indices, which are legal by construction. On zi · informed the prompt asks for a price between bounds whose
lower end is 1 or above, so 0 is always out of range. jev's 1.00s and its 0.00 all measure the adapter, not
the model. jev should be treated as a control, not a subject.

**I-6. A correction to earlier informal reporting.** During the run, tables that averaged each substrate
across all five models were used to report that substrate was "invariant". That averaging concealed I-1 (a
0.48 swing for one model on one substrate), I-2 and I-4. The per-model tests in §4.4 are the correct basis.
The dashboard's substrate heat map averages across models, so it mixes ceiling models with the one
format-sensitive model and should not be read as a substrate test. In v1 it also mixed unequal coverage; that
was fixed by the v2 reruns.

## 6. Significance

**For baseAgent's design.** In baseAgent an agent is first a plain ABM object, with LLM access as an optional
capability layered on top. The battery says three things about that capability.

- **It produces usable answers when the request is well shaped.** Most chat models are at or near 1.00 on the
  neutral described-index seams. "Usable" is the right word rather than "reliable": the battery checks form,
  not quality, and the rule still makes every decision after the first 400 in a run.
- **The fail-closed mediation design held up in operation.** Provider failures, cap refusals and malformed
  answers stayed out of the measurement and never stopped a run.
- **Substrate effects arrive only through the ports.** This makes a multi-substrate battery a sensitive test of
  port fidelity. That is how it caught the julia-wasm configuration bug, the dga divergence and the
  differences in decision sampling.

**For anyone building LLM-augmented agents.** Prompt design changes reliability by large margins, and the
direction depends on the kind of prompt. Two numbers from the same seams show the scale:
- on sugarscape, presenting the decision as a described list lifts llama-3.1-8b from 0.54 to 1.00;
- on zi, a role-play request for an open number cuts it from 0.57 to 0.28, and costs every other chat model
  as well.

There are two ways out. Switching to qwen or mistral fixes the problem even on bare prompts, and mistral is also
cheaper per decision than llama. Redesigning the prompt is the only fix that keeps a given model. Paying for
a reasoning model bought little here: gpt-5-nano cost about 20–130 times as much per decision, was never more
usable than qwen, and fell below both qwen and mistral on the role-framed seam.

**For the battery as an instrument.** Running eleven ports of the same models side by side surfaced port
divergences and a configuration bug that a single-substrate study would never have shown. The same feature
means the substrate axis needs a certification step before differences between substrates are interpreted:
proof that two ports are the same simulation and offer the same decisions.

## 7. What the battery does not show

- **Decision quality.** `accuracy` is recorded only for schelling, where it is defined to equal `format_ok`.
  The node-path zi, dga and sugarscape runs do not record whether a usable answer was a good one.
- **Behaviour beyond these settings:** above temperature 0 (if honoured at all, §2.1), with a longer output
  cap, with a pinned provider, or across model versions over time.
- **Behaviour across a whole run.** The LLM decides only the opening of each run; the rule decides the rest.
- **The Python reference path**, which uses a different denominator and is analysed separately (report #14).

## 8. Recommendations

1. ~~**Fix I-1 and re-run the 125 cells.**~~ **Done in v2** (`27f7c24`; Appendix A).
2. **Certify port equivalence before comparing substrates.** For each seam, require that every port produce
   the same outcome distribution and the same decision count for a fixed seed under the rule alone. dga fails
   today; zi and schelling need their decision points aligned.
3. **Sample LLM decisions across the run** — for example every k-th decision, with k set from the host's
   decision count — so every host exposes the model to the same phases.
4. **Separate framing from answer type and output cap.** Run the framing sub-study (report #14 §7.6) holding
   the seam fixed, and repeat role-framed zi with a larger output cap to measure how much of llama's drop is
   truncation.
5. **Record the sampling settings per row:** temperature actually applied, provider served and reasoning
   effort. Consider pinning providers.
6. **Wire `accuracy` on the node path**, starting with sugarscape (report #14 §7.5).
7. ~~**Complete schelling · informed.**~~ **Done in v2:** all models at temperature 0 on the strict parser,
   1,375 cells (Appendix A).
8. **Treat jev as a control.** Report it separately, or give its adapter real options on contentless prompts.
9. **Aggregator: partly done in v2.** `experiments/battery/refresh_dashboard.py` is now in the repository and
   imports its source mapping and contamination list from `battery_significance.py`, so the two cannot drift.
   Still open: the heat map averages across models; per-model views would be clearer.
10. **Fix the regime stamp.** `paid_cell.mjs` stamps `prompt_regime: "informed"` on every run without
    `--contentless`, including schelling's minimal-prompt runs, so the stamp is wrong there. The analysis maps
    the regime by directory, so no figure is affected.

## 9. Reproduction

```
python3 experiments/battery/battery_significance.py      # writes data/battery-significance-analysis.json
```

Fixed seed (20261001), 2,000 bootstrap resamples and 2,000 permutations. Inputs are the per-cell `runs.jsonl`
files under `experiments/results/inloop/` listed in §2.3; committed per-cell results are in
`Projects/LLMWorkflowReliabilityABM/data/cell-results/`. The power simulation in §4.4 shifted one substrate's
cells by a fixed amount and re-ran the permutation test (150 replicates × 300 permutations per shift).

## 10. Audit log (2026-10-01)

The draft was reviewed by two independent auditors: a numeric and code audit that recomputed the figures from
the raw files with its own code, and an adversarial review of presuppositions. Both are reflected above.

**Numeric audit: three blocking findings, all accepted.**
- *Seam ordering was wrong.* The draft said the neutral described seams were easiest for every model; gpt
  and mistral do best on schelling. §4.3 rewritten.
- *"Described options rescue llama" was too broad.* The directive described prompt (schelling) gives llama
  only +0.04. Restricted to the neutral described-index sub-type throughout.
- *jev cost was under-recorded* (1,303 zero-cost cells), so totals, the gpt share and the cost ratios were
  wrong. §4.5 now flags the gap, gives jev's rate on recorded cells and corrects the share to about 85%.

**Numeric audit: minor findings, all accepted.**
- The regime and substrate test families had used the contaminated sugarscape data. The exclusion was moved
  into the loader, and all figures are now recomputed on the corrected data (10,577 analysed cells).
- The q-value footnote was wrong for qwen; corrected.
- The ranges in §4.2 omitted schelling; corrected.
- gpt's dga host divergence is now noted alongside mistral's.
- "Same code path" was overstated for the zi and dga contentless data; §2.3 and §3 corrected.
- The zi duplicate count is 157, not 134.
- Four partially affected qwen cells were kept; now disclosed.
- I-4 coverage details were incomplete (seeds and call caps); now complete.
- Cost ratios, tokenizer attribution and the jev exclusion from the context figure are now stated.
- I-5 now covers jev's described-index results too.
- The decision-count range low end is 2,944, not 2,945.
- The "temperature 0 throughout" claim is softened (§2.1).
- The gpt failure-mode claim was removed; it rested on captures from a different path.

**Adversarial review: accepted.**
- Causal language. "Prompt shape" became "informed sub-type", with the confounds stated: sub-type is
  confounded with seam and answer type, plus the 8-token output cap and the earlier port versions. "Resolves
  #14" was downgraded to "confirms the hypothesised direction".
- The cross-seam llama comparison in §6 was replaced with same-seam figures.
- "Getting the interface right is worth more than upgrading the model" was deleted; the data show that
  switching to qwen or mistral fixes the problem too.
- The substrate null is now limited to sugarscape, with a power analysis and the observation that it largely
  confirms port equivalence.
- The bootstrap intervals are described as conditional, and the permutation floor is reported.
- "Reliable" became "usable".
- The cost comparison is now qualified.
- llama's schelling substrate null is flagged as confounded by I-3.
- Agreement of the dga regime direction across hosts is described as robustness, not replication.

No finding was rejected.

**v2 revision (2026-10-02).** v2 incorporates the reruns in Appendix A. The rerun plan was itself audited
before execution, by a technical audit and an adversarial review
(`tmp/by-week/2026-W40/battery-reruns.plan.md`, audit log). Every figure in this report was regenerated from
the updated data. The analysis and the dashboard now share one source mapping, and their pooled rates match
exactly.

An independent numeric audit of v2 recomputed its figures from the raw files. It confirmed the pooled rates,
intervals, regime differences, substrate tests, cost figures, totals and every v1-to-v2 change, and found four
blocking errors, all corrected:
- the count of replaced or filled cells (1,779, not 2,780);
- a miscount of the defects repaired;
- the native-host decision range (339–629, not 365–433);
- the I-4 cap count (138 at caps, not 372).

It also found ten minor errors, all corrected: interval rounding, two stale q-values, a missing host-path
figure and the mixed-date disclosure. The power simulation now lives in the analysis script with a fixed
seed and stored output, so its figures (a 0.04 llama shift is detected 85% of the time) are traceable.

## Appendix A. Reruns of failed and errant cells (v2)

**Rule, fixed before any new data was seen.** A cell was rerun only if it was short or missing, or was
measured under a protocol setting that actually applies to that model and was wrong (parser version,
temperature, or the regime's prompt). Valid cells were never replaced. Replaced rows are kept in
`runs.quarantine-*.jsonl` files beside each run, with full backups.

**Mid-run amendment.** The original completeness test required exactly 400 calls. On schelling's native host,
informed runs with the clean models often end with fewer than 400 decisions (339–629 per cell; 241 of 500 below
400), so those cells are complete with fewer calls. The test
became `llm_calls ≥ min(400, decisions)`, with a rerun only if a cell lost more than 5% of those possible calls
to provider failures.

| item | block | defect | cells | outcome |
|---|---|---|---:|---|
| A | sugarscape · contentless | julia-wasm got the informed prompt (I-1) | 125 | fixed (`27f7c24`), smoke-tested and rerun |
| A′ | sugarscape · contentless | (bridge) julia-native rerun to test for date drift | 125 | all 5 models reproduced their old rates; A accepted |
| B | zi · informed; sugarscape · informed | qwen cells cut short by the provider outage | 4 | rerun to full length |
| C | schelling · informed, non-llama | old parser; qwen/mistral at temperature 0.7; 372 short (138 at call caps of 200/300) and roughly 300 missing cells | 1,100 | rerun at temperature 0 on the strict parser with full coverage |
| C-fixup | schelling · informed | qwen cells losing more than 5% of calls to provider failures | 12 | rerun once; none remained |
| D | schelling · contentless | qwen and mistral at temperature 0.7 | 550 | rerun at temperature 0 |

Not rerun:
- **gpt-5-nano and jev in D.** Temperature does not apply to them.
- **llama's schelling cells.** They were already at temperature 0 on the strict parser.
- **The zi and dga contentless runs.** They are valid at temperature 0.
- **dga.** Its ports diverge (I-2); rerunning reproduces the divergence.
- **Host sampling.** It is a design property (I-3).

Spend on the reruns was $21.56, against a plan estimate of about $21–22. Of that, C cost $17.75, most of it
gpt-5-nano. The bridge, A′, cost $1.54 of the total; it is diagnostic and does not enter the analysis.

**Every figure that changed from v1** (pooled `format_ok`, cells):

| block | model | v1 | v2 |
|---|---|---|---|
| schelling · contentless | mistral-nemo | 0.9973 (275) | 1.0000 (275) |
| schelling · informed | gpt-5-nano | 1.0000 (259) | 0.9999 (275) |
| schelling · informed | qwen-2.5-7b | 1.0000 (194) | 1.0000 (275) |
| schelling · informed | mistral-nemo | 0.9968 (185) | 1.0000 (275) |
| schelling · informed | jev-1.13 | 1.0000 (164) | 1.0000 (275) |
| sugarscape · contentless | gpt-5-nano | 0.9620 (250) | 0.9618 (275) |
| sugarscape · contentless | llama-3.1-8b | 0.5415 (250) | 0.5399 (275) |
| sugarscape · contentless | qwen, mistral, jev | 1.0000 (250) | 1.0000 (275) |

Changed regime differences: mistral on schelling, −0.0005 → 0.0000; llama on sugarscape, +0.458 → +0.460.
Totals: v1 analysed 10,577 cells and 4.20 million decisions; v2 analyses all 11,000 cells and 4.39 million
decisions.

**Reading.** The largest change in any rate is 0.003, and no conclusion changed. Correcting the temperature,
the parser and the coverage moved mistral's schelling figures to the ceiling, consistent with the 0.7
temperature having cost it a few tenths of a percent. That supports v1's judgement that these defects did not
drive the findings. It also means the battery's headline numbers now rest on data that meets its own protocol.

**Disclosures.**
- **Mixed run dates.** The schelling blocks combine llama data from 2026-09-26 with qwen and mistral (and,
  in the informed block, gpt and jev) reruns from 2026-10-01/02; gpt and jev in the contentless block come from
  the 2026-09-25/26 run, and the sugarscape contentless block combines julia-wasm cells from 2026-10-01 with the rest
  from 2026-09-29 to 10-01. The bridge (A′) found no drift. The default request body and prompts were confirmed
  unchanged between those dates.
- **Small provider losses.** Cells that lost 5% or fewer of their possible calls to provider failures were
  kept; failed calls are excluded from both numerator and denominator.
- **Run manifests.** Each rerun directory carries a `RERUN-MANIFEST.json` with the git commit, command and date.
  The manifests record `a21168e`, the fix commit as it existed when the runs were executed. It was later
  rebased onto `main` as `27f7c24`, with identical content.
