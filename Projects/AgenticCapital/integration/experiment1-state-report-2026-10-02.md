# Experiment 1: state of the model, its outputs, and its significance

- **Date:** 2026-10-02
- **For:** Jim (harness)
- **Prompted by:** Kevin's message of 2 October, which announces Part A v3.0 and Parts B–D v0.9.
- **Reviewed:**
  - branch `agentic-capital-experiment1-spec-v3-0`, commit `7ed5cf6`;
  - the harness at `ac-k13-test-pin` (`d458a43`);
  - `integration/` and Jim's 1 October reply;
  - the Struski prior-art note;
  - report #16 and its letter 16a.
- **Battery outcomes (updated after Kevin's second message of 2 October):** §5 and §7 quote outcomes from LLM battery
  report #16 and letter 16a. Kevin's side has now read report #16 v2 and the letter, and the next spec will disclose
  that. See §7 for the one open question, which version of #16 they read.
- **Audit status:** every factual claim below was checked against the spec, the code or the record. The checks that
  were run are marked **[verified]**. The section "Audit of the first draft" lists what changed from the chat
  version.

---

## 1. Bottom line

**No study call has been made, so there are no LLM results.** What exists:

- a frozen apparatus;
- a pre-registered decision procedure;
- 44,000 control runs with no model in them;
- a production layer that now lives in the harness.

**The critical path starts with Jim: tag `harness-a12-v2`.** It is not cut **[verified]**: neither locally nor on
`origin` does it exist; the latest tags are `harness-a12-v1` and `ac-k13-test-pin`. The steps are, in order:

1. **Jim** tags `harness-a12-v2`, with gemma-3-27b's snapshot.
2. **Kevin** re-pins to configuration v12 and reruns the controls.
3. The analysis is frozen (`freeze_analysis.py`).
4. The final comparator block runs on seeds 300001–301000.
5. For each model: the screen at both temperatures, the pilot, the plan, the confirmatory runs, the diagnostics and the
   temperature-zero cells.

Jim approved v2.9 and v0.8 on 1 October, with corrections that v3.0 and v0.9 make. John's sign-off is not required for
this round of work (Jim, 2 October).

### Kevin's message, checked

| Kevin's claim | Result |
|---|---|
| 166 tests pass at `ac-k13-test-pin` | **[verified]** I ran them against a worktree of `d458a43`: 32 analysis, 57 simulation, 77 pipeline. |
| Jim's three corrections are made | **[verified]** A0/A5 now say three models were removed; C4 states the allocations as settled; B1 item 3 and A6 use the plural temperature-zero cells. |
| Protocol ceiling with the 5% retry allowance: $2,613 | **[verified]** Part C, C3. Jim estimated about $2,610. |
| The analysis reads four things from Jim's layer | **[verified]** All four exist at `d458a43` (table below). |

The four names Kevin listed, as they exist at `d458a43`:

| Name the analysis reads | Where the harness writes it |
|---|---|
| `MODEL_STATE.approved_plan.t0_screen_outcome` | `experiments/agenticcapital_production/llm_runner.py:1492` |
| `MODEL_STATE.t0_screen_closed.reason` | `llm_runner.py:1768`, which `close_t0_screen` writes |
| `SCREEN_RESULT.t0.json`: `passed`, `unusable`, `prompts`, `cutoff` | `llm_runner.py:1364` |
| `meta.draw`, `meta.distribution` on each Jev receipt | `augment/backends/openrouter.py:838–841`. The decider copies `meta` into the journal's `recv` record (`decider.py`, the success path). |

---

## 2. What the model is

**The question.** Gode and Sunder showed that a double auction gets near-full efficiency even from random traders
held to a no-loss rule. Experiment 1 asks the same question of LLM traders: **how much of the outcome comes from the
institution's rules, and how much from the trader?** The spec names three possible answers, each a result:

- **Follow:** the LLMs reproduce what random traders produce under the same rules.
- **Add:** they produce better outcomes than the rules supply.
- **Subtract:** they produce worse outcomes, for example by trading too little.

### The market

Jim's continuous double auction (`models/zi_traders.py`), driven unmodified by the simulation's own period driver.

- **Traders and periods:** 30 traders (15 buyers, 15 sellers), one unit each, 5 periods per run, at most 20 turns per
  period.
- **Book:** one standing bid and one standing ask.
- **Prices:** one grid for the whole market, 10 to 110 in steps of 5.
- **Worlds:**
  - **symmetric:** the baseline for conformity;
  - **steep:** four valuable trades and a long tail of near-miss traders who can crowd them out;
  - **lopsided:** steep demand against flat supply, where random traders' prices drift above the competitive
    interval.

### The LLM traders

- **Stateless.** Each decision is one independent call that sees only the current state. All 30 traders share one
  model and one policy.
- **They choose an index from a menu** of grid prices inside the trader's legal range: constrained arms get only the
  no-loss prices, the unconstrained arm gets the whole range.
- **Tier A** gives the trader its value or cost, the rules, and each option's earnings if it trades.
- **Tier B** adds the current book and, for each option, its consequence as the harness computes it on that book:
  trades now and earns X; becomes the standing quote; or changes nothing.
- **Model access.**
  - Every call goes through `CapabilityManager`, with one `ModelAccess` capability per trader.
  - The backends are sealed: their settings are frozen when the backend is built, checked again before every call,
    and fingerprinted on every reply (`params_digest`, `context_digest`).
- **Roster.**
  - Open weights, each at DeepInfra fp8: llama-3.1-8b, mistral-nemo, mistral-small-3.2-24b, gemma-3-27b.
  - Small closed: gpt-4o-mini, at OpenAI.
  - Inexpensive frontier: claude-haiku-4.5, through Bedrock.
  - The decisions-only model: Jev-1.13.
- **Sampling, for the chat models:** temperature 1 (0 in the robustness cells), `top_p` 1, at most 8 output tokens,
  no reasoning. Jev takes no sampling settings: its API returns its own argmax choice and the probabilities.

### The controls, all without a model

- ZI-C, random no-loss
- ZI-U, random unconstrained
- TAKE, takes any profitable crossing
- ZIP, plus a rounded-price variant and a tuned variant
- GD, a belief-based trader

### The cells, per model

| Cell | Setup | Purpose |
|---|---|---|
| LS-B, LT-B, LL-B | Tier B, no-loss menu, one per world | Conformity (symmetric, steep); price discovery (lopsided) |
| LS-A | Tier A, symmetric | What the book and the computed consequences add |
| LS-U | Tier B, unconstrained menu, symmetric | Whether the LLM avoids losses on its own |
| LS-B-t0, LT-B-t0, LL-B-t0 | Tier B at temperature 0, 60 runs each (chat models only) | Robustness labels |
| Reversed menu; finer grid | 150 calls; LL-B at spacing 1, 30 runs | Order effects; grid sensitivity |
| Extensions (optional) | Capped cells; lopsided Tier A | Scarcity; description only |

---

## 3. What it outputs

For each model, eight confirmatory contrasts, each decided at α/8 = 0.625% (Bonferroni):

| | Comparison | Margin | Possible verdicts |
|---|---|---|---|
| C1, C3 | Efficiency vs ZI-C (symmetric, steep) | 0.02 | Equivalent / materially higher / materially lower / unresolved |
| C2, C4 | Price error vs ZI-C (symmetric, steep) | 2 price units | As C1 (lower error is better) |
| C5 | Lopsided price error vs ZI-C | Materiality 5 units | Adds materially / adds / subtracts / unresolved |
| C6 | Loss shares, unconstrained | Tolerance 10%; also vs ZI-U | Disciplined / partly disciplined / not shown |
| C7 | Tier B minus Tier A, efficiency | 0.02 | As C1 |
| C8 | Efficiency vs all five informed controls | — | Outperforms all / not shown (not powered) |

These roll up into a label per cell: **follows, adds, subtracts, mixed**, or a named partial label such as "adds on
efficiency; price unresolved".

Each claim also carries:

- **A temperature-zero robustness label** (new in v3.0): **agrees at T=0**, **not contradicted at T=0**, or
  **temperature-dependent**. If the label can't be computed, the report says why; the reasons include "no T=0
  variant" (Jev), "no temperature-zero cell" (C6, C7) and "not checked at T=0", which states the cause.
- **A collapse-sensitivity qualifier** wherever a few collapsed runs that the sample didn't happen to contain could
  reverse the claim. At the planned sizes most efficiency-equivalence claims will carry it.
- **Description:**
  - how the LLMs quote;
  - unusable-reply and infrastructure counts;
  - the institution interaction;
  - each cell's lowest run;
  - for Jev, the argmax check;
  - for every call, a journal that can be replayed.

### Cost

| | Whole roster |
|---|---|
| Expected, at ZI-C's spread | $904 |
| Expected, at twice that spread | $1,427 |
| Protocol ceiling | $2,489 |
| Ceiling with the 5% retry allowance | $2,613 |
| Acton grant | $10,000 |

### What the controls already show

All from 1,000 runs per cell (`controls_v11.json`):

- **Taking every profitable crossing does worse than random.** TAKE's efficiency is 0.884 against ZI-C's 0.952 in
  the symmetric world, and 0.772 against 0.893 in the steep world. The mechanism shows in the allocation: TAKE's
  share of extramarginal trades is 32% against 17% (symmetric) and 52% against 31% (steep). Near-miss traders take the
  efficient pairs' slots.
- **The lopsided world leaves room for price discovery.** ZI-C's price error there is 11.8, GD's 2.4.
- **Unconstrained random trading is destructive.** Efficiency is 0.074 in the symmetric world and −1.500 in the steep
  world; in the symmetric world 81% of trades lose money for someone.
- **Zero institution or formal-check violations in 44,000 runs.**

---

## 4. What is distinctive

1. **LLMs are compared with zero-intelligence traders, not with humans.**
   - Struski et al. (2026, arXiv:2609.02580) benchmarked LLM traders in a CDA against Smith's 1962 human
     subjects.
   - Their agents saw the full market history, which is a strategic tier.
   - They reported no comparison with zero-intelligence traders, though their repo ships them.
   - Experiment 1 isolates the stateless tier and asks the Gode–Sunder question directly.
2. **It can conclude that an LLM conforms, not only that it differs.** Equivalence, superiority and inferiority are
   each claimed under a fixed error level per contrast. Failing to establish an improvement is never reported as
   "subtract" (A8).
3. **The ladder of controls gives "adds" content.** An LLM has to be measured against learning traders (ZIP, GD), not
   only random ones; C8 asks whether it beats all five informed controls.
4. **It separates information from rules.** In Tier B the harness computes each option's consequence, so the LLM
   need not work out what an order would do. C7 (Tier B against Tier A) measures what that package is worth.
5. **The formal checks run on every period.** Each mirrors a named Lean theorem (`ZITCDAInterface.lean`). Every
   submission is also checked as a complete transition against the declared rule.
6. **It is reproducible, and it depends on the harness's capability model.**
   - Model access is mediated by capabilities, with sealed parameters.
   - Each request is on disk before the call, and each reply before it is parsed.
   - Every LLM run is replayed from its recorded replies, with every event compared.
   - A change in the reported provider or model version halts the model's directory.
   - Every call's cost is reserved before the request and settled at its receipt.
7. **It is candid about uncertainty.**
   - The procedure is calibrated by simulation at the boundaries of every claim.
   - The spec states that a bootstrap cannot see a failure mode its sample does not contain.
   - A0 logs exactly which LLM outcomes the authors have seen.

---

## 5. Caveats on what the results will mean

- **Temperature 1 biases toward "follows".** Sampling noise adds random choices, which pushes outcomes toward the
  random traders' (A11). That favours "equivalent" on C1 and C3 and works against C8 and C6.
  - The temperature-zero cells have 60 runs each. They can flag a conclusion that depends on temperature, but they
    are not powered to establish a temperature-zero result.
- **The scope is narrow:**
  - stateless traders, not learning ones;
  - no reasoning models;
  - one shared policy across all 30 traders;
  - menu-index replies only.
- **The menu-index format bears on the battery's concern.** Letter 16a found role-framed price quoting the hardest
  form of the decision for every chat model, and suggested choosing among described offers instead. Experiment 1
  already does that, and Kevin's message of 2 October confirms it keeps the design.
  - **Untested:** each prompt opens with a role ("You are a buyer…"), and the battery never tested a role opening
    combined with a described menu. Kevin notes this himself, and notes that llama's small gain on the directive
    Schelling prompt suggests a list alone may not rescue a weak model.
  - **The gate is the pre-registered screen** (at most 6 unusable replies in 240, at each temperature). It bounds
    *unusable* replies on a fixed panel; it says nothing about whether usable choices are good. That is what the
    contrasts measure.
  - **The other side of the coin:** the results do not carry over to LLMs that state prices freely. Kevin wants any
    free-price Smith replication preceded by report #16's recommendation 4, which separates role-play from free prices
    and the 8-token cap.

---

## 6. Two issues to send back to Kevin

Both were reproduced on the branch with a short script **[verified]**.

### 6.1 The argmax check passes with nothing checked if the field is renamed

`decisions_only_argmax` (`analysis/analyze.py`) skips any `recv` record whose `meta` has no `draw` key.

- **The test:** a journal of usable Jev replies with the key renamed, in which every choice was deliberately *not* the
  argmax.
- **The result:** `{'replies_checked': 0, 'unverifiable': 0}`, and no error.
- **Severity:** latent. The backend always sets `meta["draw"]` at `d458a43`, so today's runs are checked. But the
  analysis fails open on exactly the rename Kevin's message warns about.
- **Suggested fix:**
  - count a usable reply that lacks `draw` as unverifiable, or stop when usable replies exist and none was checked;
  - add a test across the two layers that pins all four names.

### 6.2 Overlapping C5 verdicts are labelled "temperature-dependent"

`robustness_label('C5', 'adds materially', 'adds')` returns **temperature-dependent**, and so does the reverse.

- Yet "adds" (an interval below 0) is consistent with "adds materially" (an interval below −5): only the materiality
  differs.
- The code follows the spec's literal rule ("both resolved and differ"), so this is a question about the rule, not a
  bug.
- **Kevin's call:** should verdicts that point the same way, differing only in materiality, count as agreeing? The
  three-way classes of C1–C4 do not overlap, so they are unaffected.

---

## 7. A process note

A0 records every LLM outcome Kevin's side has seen. On 2 October Kevin read report #16 v2 and letter 16a, and the next
spec will disclose that this was before John approved it. So the battery outcomes quoted here are now known on his
side.

**Open question:** which version of #16 did he read? Report #16 v2 was committed at 03:45 EDT (`fc689b9`), and
Appendix B, the decision-accuracy measure, was added at 10:12 EDT (`9f8621f`). Decision accuracy (whether a choice was
a good one) is closer to Experiment 1's own outcomes than reply usability is. The disclosure should name the commit
read.

---

## Audit of the first draft

Changes from the version given in chat:

- **Provider drift:** the drift check halts *the model's directory*, not the run (A5, B3).
- **Replay:** "replayed byte for byte" became "replayed from recorded replies, every event compared". The
  byte-identity requirement applies to the prompt a recorded reply is re-applied to (A5).
- **Sampling:** temperature 1 and `top_p` 1 apply only to the chat models. Jev takes no sampling settings (A5).
- **Tier B:** "separates the decision from the LLM's grasp of the rules" overstated it. Tier B still states the rules;
  what it removes is the need to compute each option's consequence.
- **Letter 16a:** its finding is now attributed as role-framed price quoting. The letter leaves the cause open:
  framing, the open-number answer, or the output limit.
- **Menus:** "the legal options are fixed in advance" became the trader's legal range, no-loss or unconstrained.
- **Argmax issue:** its severity is now stated. It is latent, because the backend sets `draw` today.
- **After Kevin's second message (2 October):** the note on battery outcomes, the §5 caveat (the role opening and
  what the screen does and doesn't cover) and §7 (the version question).
- **Added:**
  - the cost figures as a table;
  - the extramarginal shares behind the TAKE result;
  - "not shown" as an outcome for C6 and C8;
  - the reasons a robustness label can't be computed;
  - the location of each verified name.
