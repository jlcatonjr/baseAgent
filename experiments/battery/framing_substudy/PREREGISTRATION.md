# Report #16 recommendation 4: separate framing from answer type and output cap (llama, zi seam)

**Date:** 2026-10-02 · **Project:** LLMWorkflowReliabilityABM · **Requested:** Jim, 2 October (expedite the llama
remediation). **Status:** PLANNED, revised after the `@adversarial` review (dispositions at the end). Nothing is spent
before step 5's go-ahead.

## Why

Report #16 found that casting a model as a trader and asking for a price made every chat model worse, with llama-3.1-8b
falling to 0.28 on zi. Letter 16a names three candidate causes and cannot separate them: the role framing, the
open-number answer, and the 8-token output cap. Report #14 §7 item 6 records what was seen in a few captures: on "you
are a seller in a continuous double auction" llama writes prose and sometimes refuses ("I cannot participate in illegal
activities"). That rate is anecdotal: **no role-framed llama reply was ever persisted.** The only zi capture file,
`data/captures-gz/paid-zi-v1-python`, is the bare-count regime and holds no llama replies.

**What it serves:**
- **Kevin's Smith replications:** any design with traders naming free prices waits on this test (his message of
  2 October).
- **Experiment 1, indirectly:**
  - llama is in Experiment 1's roster and will face its pre-registered screen (at most 6 unusable replies in 240, at
    each temperature) on a prompt that opens with a role and gives a described menu, under an 8-token cap.
  - The battery never tested that combination. This sub-study comes near it with its own prompts, which give no value
    sentence, no earnings and no rules, so it is **not** Experiment 1's prompt.
  - It is not on Experiment 1's critical path: the screen decides llama's entry whatever this finds.

## The prompts in play

| | Battery zi (`model-hosts.mjs:167`, `native_augmented_host.mjs:204`, `models/zi_traders.py:273`) | Experiment 1 (Part A appendix) |
|---|---|---|
| Role | "You are a {role} in a continuous double auction." | "You are a {role} in a market for one good." |
| Content | Public state (best bid, best ask, ceiling). The value is not stated, but the range implies it: a buyer's range ends at its value, a seller's starts at its cost (`zi_traders.py:263`) | Value, objective, the full rules, the book |
| Answer | "Reply with ONLY a single integer between lo and hi (inclusive)." The range can span up to about 200 integers | A numbered menu with earnings; "Reply with ONLY the number of your choice." |
| Cap and temperature | 8 tokens, T=0, provider not pinned or recorded | 8 tokens, T=1 (core) and 0; DeepInfra fp8 pinned |

## Design

**Unit.** One call on one fixed market state. Within a panel, every arm asks the same states, so arms are compared in
pairs on identical states. That holds the seam fixed. At T=0 a reply is deterministic per state, so the inference is
about **these panels**, not a wider population of states.

**Jim's decisions (2 October):**
- **Panel P's choice set:** 21 consecutive integers at a seeded random position inside each state's no-loss range.
  The free arm states that window; the two list arms show the same 21 prices.
- **Panel N's hosts:** the 5 native hosts now. **Follow-up:** add the WASM ports once their current
  remediation/development is complete. Report #17 found the six WASM builds share one JavaScript model, which would
  be counted once.

**Two panels** (no Experiment 1 state, prompt, golden file, world or screen seed in either):
- **Panel P (main):**
  - 240 states drawn once, with a recorded seed, from rule-only runs of the Python zi model;
  - balanced over buyers and sellers and over book states (empty, bid only, ask only, both);
  - every state's range clipped to a fixed-length window (step 2), so menus have the same length everywhere.
- **Panel N (reproduction):**
  - 240 states taken in order from the first 400 decision points of the node hosts' zi runs;
  - the hosts' own loop, on a stub backend that returns the rule's choice (no calls);
  - this is the closest available stand-in for the states behind the battery's 0.28. The battery's states were
    shaped by the LLM in the loop across 11 substrates, so even Panel N is an approximation.

**Arms** (llama-3.1-8b at T=0, pinned to DeepInfra fp8 with the uniform parameters of Experiment 1's A5: `top_p` 1,
penalties 0, no reasoning), on Panel P:

| Factor | Levels |
|---|---|
| Framing | **cda:** the battery's sentence. **market:** "You are a {role} in a market for one good." **none:** no role sentence; the side is stated by the action itself ("Choose a bid price for one unit." / "Choose an ask price for one unit."; fixed in step 2 with golden files) |
| Answer type | **free:** the battery's integer-in-range line, over the clipped range. **free-on-grid:** the same window shown as a list of prices; reply with one listed *price*. **menu:** the same list numbered; reply with the *index* |

- 3 × 3 = **9 arms**, all at cap 8.
- *free-on-grid* and *menu* differ only in what the reply names (a price or an index), at the same prompt length.
- *free* against *free-on-grid* isolates whether the options are listed at all.
- Prompt tokens are recorded for every call.

**Cap** (the review showed that at T=0 a 64-token reply begins with the 8-token one, so the strict parser rarely
rescues a cap-8 failure at cap 64):
- **Primary measure:** the persisted text of every cap-8 failure, classified as truncated mid-structure (an unclosed
  fence or think tag, or `finish_reason == "length"` with no number yet), prose, or refusal.
- **Secondary check:** cda × free and market × menu at cap 64 on Panel P, scored with the strict parser and, as a
  pre-registered secondary, a lenient parse (the first in-range integer anywhere).
- Before step 5, confirm that DeepInfra through OpenRouter reports `finish_reason`.

**Reproduction and provider:**
- **R-unpinned:** the battery's exact request (cda × free, cap 8, T=0, provider not pinned) on Panel N.
- **R-pinned:** the same on Panel N, pinned to DeepInfra fp8.
- **Acceptance band:** the reproduction is "consistent" if R-unpinned's usable rate lies within ±0.10 of 0.28.
  Otherwise the report says the battery figure is not reproduced on this panel, and it reads the arms only against
  each other, not against 0.28.
- **Provider contrast:** R-unpinned against R-pinned. It is a contrast in its own right, since the battery never
  recorded its provider.
- **Panel bridge:** R-pinned on Panel N against cda × free on Panel P (unpaired).

**Temperature and control model:**
- llama's 9 arms again at T=1 (Experiment 1's core temperature), one call per state.
- mistral-nemo, which was near 100% in the battery, on the 9 arms at T=0. It shows whether an effect belongs to llama
  or to the prompt.

**Calls:**

| Cells | Calls |
|---|---|
| 9 llama, T=0 | 2,160 |
| 2 cap-64 checks | 480 |
| 2 reproduction | 480 |
| 9 llama, T=1 | 2,160 |
| 9 mistral-nemo | 2,160 |
| 1 action-line ablation (A0) | 240 |
| **Total** | **7,680** |

- About 2M input tokens, so **under $0.15 expected** at DeepInfra's prices.
- Hard cap **$2** through the battery ledger.

**Measures, per reply** (offline, from the raw text, which is persisted in full for every call):
- **usable:**
  - free answers: the battery's strict parser;
  - free-on-grid: the strict parser plus membership in the listed prices;
  - menu answers: `parseIndexStrict`, with a flag on any reply that equals a listed *price* rather than an index (a
    false usable).
- **refusal:** a pre-registered pattern list.
- **prose:** text, neither a number nor a refusal.
- **truncated:** as above.
- **Audit:** every non-usable reply is classified again by hand, blind to arm; the agreement with the pattern list is
  reported.

**Pre-registered analysis** (frozen in step 3, before any call; description, not a confirmatory family):
- **Per arm:** the usable rate with a 95% Clopper-Pearson interval; the refusal, prose and truncation shares; the mean
  prompt tokens.
- **Paired effects on Panel P** (exact McNemar, with the discordant counts):
  - **framing family:** cda vs none and cda vs market, at each answer type;
  - **answer family:** free vs free-on-grid, and free-on-grid vs menu, at each framing.
  - Holm's correction within each family. A full 3 × 3 table shows the interactions.
- **Reading rule:** an effect is *attributed* to a factor only if its paired difference is at least 10 percentage
  points and the Holm-adjusted test rejects at 5%. Otherwise it is "not separated".
- **Also reported:**
  - the cap breakdown;
  - the reproduction against its band;
  - the provider contrast;
  - T=1 against T=0;
  - the mistral-nemo arms.

## Contamination guard (Experiment 1)

- No Experiment 1 prompt, golden file, screen panel (seed 20261002) or world is used.
- Even so, the design resembles Experiment 1's screen: 240 balanced states, one call each, the usable rate. Its
  market × menu arm is the nearest battery analogue to llama's screen. Decisions on Experiment 1's side are still
  open (allocations after the pilot, the reserve), so the results are **more than descriptive** for Experiment 1. They
  belong in Part A A0's log category "valid-reply rates" if Kevin's side reads them.
- **Default: sealed until llama's Experiment 1 screens are recorded.**
  - The results file is committed only as a SHA-256 hash, which is sent to Kevin.
  - The full results are released when his screens are recorded, or sooner if he asks, at his choice and with his
    disclosure.
  - Report #18 is drafted against the sealed file.

## Steps (see the steps CSV)

1. **Panels:**
   - P from rule-only Python zi runs: a seeded draw of 240, with the window clipping;
   - N from the node hosts' first-400 decision points, on the stub backend;
   - both persisted with their hashes.
2. **Arm renderers:** framing (cda, market, none) × answer (free, free-on-grid, menu); golden files and tests; the
   refusal pattern list.
3. **Freeze the analysis and its rules;** dry-run on a stub backend (no calls) with scripted replies that reach every
   classifier path. Confirm that `finish_reason` is reported (one call, under $0.001, with Jim's go-ahead in step 5's
   approval).
4. **Review:**
   - `@adversarial`: a re-check of these dispositions;
   - `@security`: keys, the $2 cap, the provider pin, the sealing;
   - `@code-hygiene`: `experiments/battery/framing_substudy/`.
5. **Paid run** (Jim's go-ahead): 7,440 calls, cap $2. The raw replies are persisted to a sealed results directory.
6. **Analysis and report #18:** sealed until release.
7. **Close-out:**
   - `@technical-validator`;
   - `@conflict-auditor`;
   - report #16 §8 (recommendation 4 done, with a pointer to #18);
   - the work summary;
   - commit and push (the hash only, until release).

## Not in scope

- The other battery models beyond the mistral-nemo control.
- Other seams.
- Experiment 1's own prompts.
- Recommendations 2 and 3 (`port-certification.plan.md`, with John).

## `@adversarial` review (2 October) and dispositions

| # | Finding | Disposition |
|---|---|---|
| 1 | Critical: the cap factor is nearly empty at T=0 (the cap-64 prefix equals the cap-8 reply; the strict parser reads the first token) | **Accepted.** Cap demoted to a classification of cap-8 failures, with two cap-64 checks and a lenient secondary parse |
| 2 | High: the anchor cannot reproduce 0.28 (pooled, LLM-shaped states; provider unrecorded) | **Accepted.** Panel N; a ±0.10 acceptance band with a stated reading if missed; the provider contrast made explicit |
| 3 | High: the menu changes more than the answer type (length; a price read as an index; the value leaks through the range) | **Accepted.** Fixed-length window; a free-on-grid arm; the false-usable flag; prompt tokens recorded; the range note added above |
| 4 | Medium: contamination is undersold | **Accepted.** Sealed by default, the hash sent to Kevin, release at his choice |
| 5 | Medium: about 40 uncorrected contrasts; inference only over the panel | **Accepted.** Holm within families, an interaction table, and the scope stated |
| 6 | Low: the "none" wording, a blind audit, `finish_reason` | **Accepted.** Wording fixed above; every non-usable reply audited blind; `finish_reason` confirmed before step 5 |

## Second review round (2 October, before the paid run) and dispositions

The implementation is in `experiments/battery/framing_substudy/`. Three reviewers looked at it before any paid call.

**`@adversarial` re-check:**

| # | Finding | Disposition |
|---|---|---|
| 1 | High: the shared action line ("Choose a bid price for one unit.") is not in the battery prompt and may itself help | **Fixed:** an ablation arm A0.cda.free without it, paired with L0.cda.free; the bridge reports both |
| 2 | High: echoes ("bid 98", "0: bid 98") fail the strict parser and count against grid and menu | **Fixed:** a pre-registered `echo` class; the answer family is analysed both strict and echo-tolerant |
| 3 | High: the $2 cap needs a reported cost | **Fixed:** the probe confirmed `usage.cost` is reported; a ceiling-price fallback means the cap always trips |
| 4 | Medium: "truncated" absorbs prose at cap 8 | **Fixed:** split into `cut_structure` and `cut_before_number`; the cap is attributed only on cap-64 lenient evidence |
| 5 | Medium: infrastructure failures in the denominators | **Fixed:** excluded and counted |
| 6 | Medium: RU vs RP also changes the request parameters | **Fixed:** RP is RU's battery request plus the provider pin, nothing else |
| 7 | Low: curly apostrophe in the refusal patterns | **Fixed** |
| 8 | Low: windows of 21 starting at 21 or above limit Panel P to wide ranges | **Stated** in the scope |

**`@security`: PASS with conditions.**
- the probe confirms the cost (done: a number, reported);
- `sealed/` is ignored by git (checked before `--live`);
- only the SHA-256 is committed;
- a row in the security log;
- the key is scrubbed from stored strings (done).

**`@code-hygiene`: PASS with conditions.**
- **Done:** the key scrub; the provenance record in `sealed/provenance.jsonl`; `ANALYSIS_FROZEN.json`; tests for the statistics; `analyze.py` renamed `analyze_framing.py` with paths from its own folder.
- **Kept:** async `fetch` instead of the battery's synchronous curl, because the run needs `finish_reason`, which the battery backend drops. The probe shows fetch reaches the endpoint here.
