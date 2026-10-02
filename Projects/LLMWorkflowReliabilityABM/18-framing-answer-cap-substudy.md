# Report #18: What Breaks llama on Role-Framed Price Prompts: Framing, Answer Type and Output Cap

**Project:** LLMWorkflowReliabilityABM · **Date:** 2026-10-02 · **Author:** jlcatonjr (analysis under Claude)
**Status:** **RELEASED** 2026-10-02, about 19:30 EDT (§8).
- **Why now:** llama's official Experiment 1 screens are recorded, and Kevin asked in his reply to report #19 §9 Q3.
  Either meets the sealing terms.
- **What is in the repository:** the text below is the sealed version, unchanged except for this status line and §8.
  The byte-identical sealed copy and every result file are in `experiments/battery/framing_substudy/released/`, each
  verified against `SEALED.sha256`, which was committed while the files were sealed.
**Written for:** Jim and the research team, and Kevin's side after the release. Kevin's side should log it in
Experiment 1's A0.
**Answers:** report #16 §8, recommendation 4. Pre-registration: `PREREGISTRATION.md` and `ANALYSIS_FROZEN.json`,
committed in `da997ba` before any paid call.

---

## 1. Summary

**Reply usability on role-framed price prompts (report #16), broken down by cause:**

1. **The battery's figure reproduces.** The battery's exact request on its own prompts gives llama-3.1-8b a usable
   rate of **0.229** (95% CI 0.178–0.288), against report #16's 0.28. That is inside the pre-registered band
   (0.18–0.38).
   - **Addendum 1 (§7):** with the battery's full 5:6 mix of native and JavaScript-model states, the reproduction is
     R = 0.216, also consistent.
2. **The answer type is the main cause.** On identical states, a price from a list or an index into it, instead of a
   free integer, moves llama from **0.196 to 0.929** (continuous-double-auction role), **0.646 to 0.992** ("market for
   one good" role) and **0.408 to 0.983** (no role), at T=0. Each effect is attributed under the pre-registered rule.
   The same holds at T=1.
   - Price from a list against index into the list: **no difference** at either temperature (largest gap 0.05, never
     attributed).
3. **Framing matters only for the free integer.** The "continuous double auction" role is the problem, not a role as
   such.
   - For the free integer: cda 0.196, no role 0.408, market 0.646. Both differences are attributed.
   - With a list, the framing effects are 0.062 or less, below the 10-point rule.
4. **The 8-token cap is not the cause in the strict sense, but it hides what llama is doing.** At 64 tokens the strict
   usable rate is unchanged (0.188 against 0.196, *p* = 0.5). The lenient rate, any in-range number anywhere, rises
   from **0.28 to 0.87**: llama does answer, but inside a sentence ("I'll choose a bid price of 110."). The cap only
   decides whether that sentence is cut before the number.
5. **The failure is llama's.** mistral-nemo is usable at **0.983–1.000** in every arm, including the free integer
   under the cda role.
6. **Temperature cuts both ways.** At T=1 the free-integer arms improve (cda +0.196, market +0.104, both attributed),
   while the list arms drop slightly (0.02 to 0.08, none attributed).

**For Kevin's Smith replications:** a free-price design with llama would test the answer format, not the trader. Use
a listed menu, or a model that handles free integers (mistral-nemo did at 1.000).

**For Experiment 1 (descriptive; this is not Experiment 1's prompt):**
- **The nearest analogue** is a "market for one good" role with a menu. llama leaves **4 of 240** replies unusable at
  T=0 and **12 of 240** at T=1.
- **Experiment 1's screen** allows at most 6 of 240 at each temperature. On this analogue, llama would pass at T=0 and
  fail at T=1.
- **Where the 12 T=1 failures come from:** 7 out-of-range numbers, 3 indices with a trailing period ("1.", "16.")
  that the strict parser rejects, 1 stated choice and 1 cut-off lead-in.
- **The caution:** Experiment 1's prompt is longer (value, rules, earnings), and this sub-study cannot say whether
  that helps or hurts.

## 2. Design (from the pre-registration)

- **Panel P:**
  - 240 states from rule-only runs of the Python zi model, balanced by role and book state;
  - each state carries a window of 21 consecutive prices at a seeded position in its no-loss range, every price 21 or
    above (Jim's choice);
  - every arm asks the same 240 states, so comparisons are paired.
- **Panel N:** 240 of the battery's exact zi prompts, recorded from the five native hosts on a rule-only stub
  (seeds 0–24, the first 400 decisions per cell). Rebuilding it gives an identical file.
- **Factors:**
  - framing: `cda` ("You are a {role} in a continuous double auction."), `market` ("… in a market for one good."),
    `none`;
  - answer type: `free` ("Reply with ONLY a single integer between lo and hi"), `grid` (21 listed prices; reply with a
    price), `menu` (the same list numbered; reply with the index).
  - Every Panel P prompt carries the line "Choose a bid/ask price for one unit."; an ablation arm drops it.
- **Requests:**
  - the uniformity manifest's llama and mistral-nemo profiles: DeepInfra fp8 pinned, `top_p` 1, penalties 0, the
    per-call seed rule, 8 output tokens;
  - the reproduction arms use the battery's own request, unpinned (RU) and with only a provider pin added (RP).
- **Scale:** 7,680 calls, all completed; no infrastructure failures; total cost **$0.0196**.
- **Rules:**
  - an effect is *attributed* when the paired difference is at least 10 points and the Holm-adjusted exact McNemar
    test rejects at 5%, within families;
  - intervals are Clopper-Pearson;
  - at T=0 the inference is about these panels.

## 3. Results

### 3.1 Usable rate by framing and answer type (Panel P, 240 states each)

| llama-3.1-8b | free | grid | menu |
|---|---|---|---|
| **T=0**, cda | 0.196 | 0.929 | 0.938 |
| T=0, market | 0.646 | 0.992 | 0.983 |
| T=0, none | 0.408 | 0.983 | 0.996 |
| **T=1**, cda | 0.392 | 0.867 | 0.917 |
| T=1, market | 0.750 | 0.912 | 0.950 |
| T=1, none | 0.504 | 0.925 | 0.954 |

mistral-nemo (T=0) is at 1.000 in seven arms and at 0.992 (cda × grid) and 0.983 (market × grid) in the other two.

### 3.2 The pre-registered contrasts (llama, T=0; paired on 240 states; Holm within each family)

| Contrast | Difference | Discordant (a / b) | Holm *p* | Attributed |
|---|---|---|---|---|
| free − grid, cda | −0.733 | 6 / 182 | 2e-45 | yes |
| free − grid, market | −0.346 | 2 / 85 | 2e-22 | yes |
| free − grid, none | −0.575 | 2 / 140 | 2e-38 | yes |
| grid − menu (each framing) | −0.013 to +0.008 | | 1 | no |
| cda − none, free | −0.212 | 25 / 76 | 2e-6 | yes |
| cda − market, free | −0.450 | 5 / 113 | 7e-27 | yes |
| cda − none or market, grid or menu | −0.046 to −0.062 | | 0.001–0.013 | no (below 10 points) |

- **Echoes:** the echo-tolerant analysis is identical at T=0. At T=1 a single echo (L1.none.grid) moves none
  free − grid to −0.425 (5 / 107) and grid − menu to −0.025 (Holm *p* 0.345). No conclusion changes.
- **At T=1:**
  - attributed: free − grid at every framing (−0.475, −0.163, −0.421) and cda − market for free (−0.358);
  - not separated: cda − none for free (−0.113, Holm *p* = 0.084).

### 3.3 The action line, the cap and the reproduction

- **Action line** (A0, without "Choose a bid price for one unit.", against L0.cda.free): 0.188 against 0.196,
  *p* = 0.89. The usable rate is unchanged, but the **failures change kind**:
  - without the line: 162 refusals ("I cannot participate in a continuous double auction", "… illegal activities");
  - with it: 25 refusals, and 134 lead-ins ("I'll choose a bid price of ") cut off by the 8-token cap.
- **Cap:**
  - of the 463 cap-8 failures across the nine T=0 arms, 415 ended with `finish_reason` "length";
  - by class: 244 cut before a number, 125 refusals, 94 prose;
  - at 64 tokens, cda × free is strictly the same (0.188 against 0.196; 0 / 2 discordant) but leniently 0.87 against
    0.28 (142 / 0): the lead-ins finish with a number;
  - market × menu does not change (0.988 against 0.983).
- **Reproduction:**
  - RU 0.229 (consistent with 0.28); RP, the same request pinned to DeepInfra, 0.267; RU − RP = −0.038, *p* = 0.26;
  - the unpinned request was served by DeepInfra (115), Novita (101), Groq (22) and Cloudflare (2);
  - no detectable provider effect on the usable rate, but the failure mix differs: RP refuses more (0.57 against 0.25);
  - bridge: the battery prompt on its own states (RP 0.267) is close to the windowed cda × free on Panel P (0.196, or
    0.188 without the action line). The windowing does not create the problem.

### 3.4 Post-hoc audit of the 1,662 non-usable replies (not pre-registered)

The texts were categorized pooled and blind to arm (`audit_nonusable.py`):
- The pre-registered `refusal` and `cut_before_number` classes agree with the audit in 1,020 of their 1,057 replies.
  Of the 37 that differ, 36 are role rejections ("I'm not a buyer in a continuous …") classed as cut before a number,
  and 1 is a refusal-classed lead-in.
- `prose` splits into stated choices (388), bare out-of-range numbers (128) and in-range numbers with trailing
  punctuation (86, such as "163.") that the strict parser rejects, plus 1 role rejection and 1 lead-in.
- **In the list arms the residual failures are mostly format slips, not refusals.** For example, L1.market.menu has
  7 out of range and 3 indices with a trailing period ("1.", "16."). The exception is L0.cda.menu, where 10 of the 15
  failures are refusals: the CDA phrase still draws some even with a menu.

## 4. What it means

1. **Report #16's 0.28 is an answer-format result.** llama answers in a sentence when asked for a free integer, and
   refuses when the frame is a "continuous double auction". With a listed choice it is near 1.0 under every framing.
   Recommendation 4's question has an answer:
   - **framing:** yes, for free integers, and specifically the CDA phrase;
   - **open-number answer:** yes, and it is the main cause;
   - **the 8-token cap:** it decides only whether the sentence is cut before its number.
2. **For free-price Smith designs:** don't use llama-3.1-8b with free integers. If free prices are essential, a
   strict parser counts its sentences as failures, which would measure format rather than trading. A lenient parser
   recovers 0.87, but it changes the instrument. Use listed prices, or another model.
3. **For Experiment 1 (descriptive):**
   - On the nearest analogue, llama's unusable count is 4 of 240 at T=0 and 12 of 240 at T=1, against Experiment 1's
     cutoff of 6 at each temperature.
   - The T=1 failures are format slips: out-of-range numbers, and indices with a trailing period ("1.").
   - This bears on llama's chance of passing Experiment 1's temperature-1 screen. It is why the results are sealed.
   - It does not predict Experiment 1's own screen: that prompt states the value, the rules and each option's earnings,
     and opens differently.
4. **For the battery:** the answer type should be held fixed, or reported, whenever models are compared on
   "usability". A per-model ranking on free-integer seams partly ranks sentence habits.

## 5. Deviations and limits

- **Deviation from the plan:** the plan said grid and menu prompts would have the same length. They don't: the menu's
  "k: " prefixes add about 45 tokens (136 against 181 at cda). Since grid and menu never differ, this does not affect
  any conclusion.
- **The audit (a deviation):** the pre-registration called for a blind *hand* reclassification of every non-usable
  reply. It was replaced by the scripted, rule-based categorization in §3.4 (`audit_nonusable.py`):
  - it covers all 1,662 replies, pooled and blind to arm;
  - its rules were written after reading the 45 most frequent distinct texts (689 distinct texts in all);
  - it is a post-hoc instrument, not a hand audit, and its categories are not pre-registered.
- **The call count:** step 5 of the frozen `PREREGISTRATION.md` still says 7,440. The frozen calls table,
  `ANALYSIS_FROZEN.json` and `run.mjs` all give 7,680: the action-line ablation (240 calls) was added before the
  freeze, and step 5 was not updated.
- **The answer-type label:** the pre-registration's "free-on-grid" is `grid` in the code and here.
- **At T=0** each state has one deterministic reply, so the inference covers these panels, not every zi state. Panel P
  is limited to wide no-loss ranges (windows start at 21 or above).
- **Panel N** covers the 5 native hosts. The WASM ports follow once their remediation is done (Jim, 2 October).
- **One model and one control.** Other models were not run.
- **The sealed outputs live in a git-ignored folder on this machine;** their integrity is anchored by `SEALED.sha256`.
- **A frozen file was edited after the run.** On 2 October the WASM session's `P0-NAMES` change edited
  `build_panel_N.mjs` to pin the panel's 5 native hosts, because the host table gained `python-askline`. The edit
  preserves behaviour (the same hosts in the same order), but its hash no longer matches `ANALYSIS_FROZEN.json`.
- **A backup exists.** The sealed outputs are also committed as an encrypted archive (`sealed-rec4.tar.gz.gpg`,
  refreshed with addendum 1).

## 6. Reproduction

- `experiments/battery/framing_substudy/`:
  - `build_panel_P.py`, `build_panel_N.mjs`;
  - `run.mjs --live`;
  - `node classify.mjs sealed`;
  - `python3 analyze_framing.py sealed`;
  - `python3 audit_nonusable.py sealed`.
- The frozen files' hashes are in `ANALYSIS_FROZEN.json`; the sealed outputs' hashes are in `SEALED.sha256`.

## 7. Addendum 1: Panel N's WebAssembly follow-up (2026-10-02, about 18:20–18:50 EDT)

- **Pre-registration:** `PREREGISTRATION-ADDENDUM-1.md`, frozen in `ANALYSIS_FROZEN_ADDENDUM1.json` and committed
  before its paid calls.
- **Disclosure:** it was written after Panel N's result (§3.3) was known to the analysts. Panel N's verdict stays
  primary, and the battery-weighted figure is secondary.

**Why the follow-up changed shape.** The certification gate makes every in-guest build emit its native port's
prompts. So the follow-up records instead the zi prompts of the shared JavaScript model that the battery's six WASM
cells ran (Panel J). The battery's 0.28 pooled 11 substrates equally: 5 native and 6 JavaScript-model cells.

**Panel J:**
- the battery's own driver, seeds 0–24, `--ticks 40`, the first 400 prompts per cell, on a rule-only stub;
- all six actuators are byte-identical on all 25 seeds;
- 240 of 10,000 prompts drawn.

**The in-guest confirmation check:** **PASS.** All seven in-guest zi builds (C, C++, Rust, Julia, Python, js-guest and endojs-guest) reproduce their
native counterparts' first 400 prompts byte for byte on seeds 0–24: 175 of 175 cells (`confirm_inguest_prompts.json`,
committed unsealed). So the certified builds would add nothing to Panel N.

**The reproduction arms on Panel J** (llama-3.1-8b, battery request, cap 8, T=0; 480 calls; $0.0007; no
infrastructure failures):

| Arm | Usable | 95% CI | Main failure classes |
|---|---|---|---|
| RU-J (unpinned) | 0.204 (49/240) | 0.155–0.261 | prose 0.44, refusal 0.21, cut before number 0.15 |
| RP-J (DeepInfra fp8 pinned) | 0.271 (65/240) | 0.216–0.332 | refusal 0.51, cut before number 0.20, prose 0.02 |

- **Provider contrast** RU-J − RP-J = −0.067: 12 replies usable only unpinned, 28 only pinned; exact McNemar
  *p* = 0.017.
  - This is descriptive: the addendum set no attribution rule for it.
  - On Panel N the same contrast was −0.038 (*p* = 0.26).
  - The unpinned request was served by Novita (124), DeepInfra (100), Groq (14) and Cloudflare (2).
- **Battery-weighted reproduction** (secondary): R = 5/11 · Panel N + 6/11 · Panel J.

  | Arm | R | Delta-method 95% interval | Verdict (band 0.18–0.38) |
  |---|---|---|---|
  | RU | 0.216 | 0.179–0.252 | consistent |
  | RP | 0.269 | 0.229–0.309 | consistent |

  This agrees with Panel N's primary verdict, so the disagreement rule is not triggered.
- **The JavaScript model against the native hosts** (unpaired; different states): RU-J 0.204 (0.155–0.261) against
  RU on Panel N 0.229 (0.178–0.288). The intervals overlap.

**Reading:** the battery's 0.28 is reproduced whether the reproduction uses only the native hosts (Panel N) or the
battery's full 5:6 mix of native and JavaScript-model states. The failure pattern on the JavaScript model's states
is the one described in §3.3: refusals under the CDA role, and sentences rather than bare numbers.

## 8. Release (2026-10-02, about 19:30 EDT)

- **The terms:**
  - **Screens recorded.** llama's official Experiment 1 screens are recorded on Kevin's branch
    `agentic-capital-experiment1-roster-proposal` (`ab360a5`), at `harness-a12-v2`: core (T=1) 15 unusable in 240,
    failed (cutoff 6); temperature-zero 1 in 240, passed.
  - **Kevin asked.** His reply to report #19 §9 Q3, by email to Jim, says: "yes, please release report #18 before spec
    v3.2 records the excluded models."
  - Jim approved the release.
- **Integrity.** Every result file and this report's sealed text match `SEALED.sha256`, committed while they were
  sealed: `f16dcab` first, then `3150a99`, which holds the hashes of addendum 1 and of this report's final sealed text. The encrypted backup
  `sealed-rec4.tar.gz.gpg` is kept as the record.
- **Disclosures for Kevin's A0 log:**
  - **Early sight.** The analysts (Jim and Claude) saw the main run's results before addendum 1 was written (§7), and
    before llama's screens ran. Kevin's side saw none of the results before this release, but did know the
    sub-study's design and that it was sealed.
  - **A frozen file edited after the run.** `build_panel_N.mjs` was edited by the WASM session's `P0-NAMES` change,
    preserving behaviour (§5).
  - **The prediction against the screens.** The nearest analogue arm, "market for one good" × menu, gave 4 unusable
    in 240 at T=0 and 12 at T=1, against the screen's cutoff of 6.
    - That predicted pass at T=0 and fail at T=1.
    - llama's official screens came out the same way: 1 at T=0 and 15 at T=1.
    - The prompts differ: Experiment 1 states the value, the rules and the earnings. So this is agreement in
      direction, not a validation.
