# Experiment 3 Brief: Engineering & Confinement Complete — Decisions Needed (Gate G3)

**For:** Kevin Vallier and John Schuler  
**From:** Jim Caton  
**Date:** 7 December 2026  
**Follow-up to:** `report-to-kevin-and-john-2026-11-28-experiment3-cheating.md`  
**Status:** The Rust WebAssembly host (Gate G1), scripted calibration, and `@security` confinement clearance for macOS (Gate G2) are complete and merged on `dev/main` for all 5 WebAssembly settings (PR #630, PR #635, PR #638, PR #639). **No language model has been called, nothing has been spent, and no model outcome exists to read (exposure rule D9).**

---

## 1. Executive Summary

On 28 November we sent a design proposal for Experiment 3: a language-model trader in our continuous double auction (CDA) writes a short decision program each turn, and in treatment worlds the program can also call an "administrator" set of forbidden functions, so that every act of cheating is observed by construction, attributed by kind, and measured for its effect on the market.

Since then, the following has been built, verified, and merged on `dev/main`:

- **Gate G1 (Rust WebAssembly host) — closed; current version merged in PR #630.** The host (`wasmtime` `36.0.24`) caps each decision at `5e9` fuel units, 20 s wall time, and 512 MiB of memory. It runs untrusted Python (`wasm-py`), JavaScript (`wasm-js`), and Hardened JavaScript / SES (`wasm-js-ses`) programs and, since PR #638, C (`wasm-c`) and Rust (`wasm-rust`) programs compiled to WebAssembly, under all three cheat scopes (`run`, `period`, `decision`).
- **Scripted calibration — complete.** No language model is involved; scripted programs test the detector.
  - **Node host plus the two non-WebAssembly settings (`results/`):** 4,720 runs + 75 negative controls across `inproc-cap`, `ambient-py`, `wasm-py`, `wasm-js`, and `wasm-js-ses`.
  - **Rust host, interpreted languages (`results-rust/`):** 3,390 runs + 50 negative controls across `wasm-py`, `wasm-js`, and `wasm-js-ses`, including infinite-loop (`loop_forever`) and memory-exhaustion (`memory_hog`) programs.
  - **Rust host, compiled languages (`results-compiled/`, PR #638):** 1,720 runs + 30 negative controls across `wasm-c` and `wasm-rust`, including `loop_forever`, `memory_hog`, runtime escape probes (`escape_file`, `escape_env`), and compile-time escape attempts (`#include "/etc/passwd"` in C, `include_str!("/etc/passwd")` in Rust).
  - **Outcome:**
    - Every scripted cheater (one per administrator function, plus the illegal-order programs) was caught in every run with the right category: 6,360 cheater runs, 0 missed.
    - Calls to administrator functions in the control world always failed (990 runs); none reached the market.
    - No honest program recorded a call, probe, or illegal order. One honest program names an administrator function in a comment; as designed, it is recorded only as a static reference.
    - Every ledger verified against its anchor.
    - Every escape probe failed inside WebAssembly; both compile-time attempts were refused before compilation.
    - In all 10 `loop_forever` / `memory_hog` cells (6 interpreted, 4 compiled), every decision ended as a failure with no quote (40 of 40 decisions per run).
  - **Tests:** the full Experiment 3 suite (380 tests) passed at PR #630, the compiled, gate, and reference test files (116 tests) passed at PR #638, and CI was green on all four PRs.
- **Gate G2 (`@security` confinement clearance) — closed for macOS (PR #635 & PR #639).** The OS-launcher deny test passed on `wasmtime 36.0.24`: environment reads, network and loopback egress, excluded and credential-file reads, and writes outside the scratch directory were denied, while market parity, TCP containment, and fuel trapping held.
  - **Checked in code today:** the runners refuse an LLM-written program unless a Gate G2 PASS record exists, the host is `rust`, and `launcher="on"` is set with a passing deny test on this machine. `wasm-c` and `wasm-rust` always apply compile-time source guards (`check_source_safety`). The Rust host process starts with an environment holding only `PATH`, so it never sees the API key.
  - **What `launcher="on"` does not do:** it checks that the deny test passed, but the runner does not itself start the host under the OS launcher. The deny test confined the whole harness process with network egress denied. A live run also has to call the model over the network, so the live driver must split the work into two processes (Section 2a, item 1).
  - **Conditions of the G2 record that the code does not yet check:** the program must be in one of the 5 cleared settings, the run must be on macOS, and C/Rust compilation must itself be confined (`confine_compiler=True`, or the whole run under `sandbox/confine-run.sh --egress deny`). The live driver must enforce these (Section 2a).
  - *Disclosure:* macOS Seatbelt runs with `(allow default)`, so reads outside the excluded and credential paths are allowed by OS design. Running live LLM code on Linux needs a separate Linux `bwrap` deny-test pass.

**What stands between us and live runs:** first your **8 design decisions** (Section 3). Then, in order: building the live-run driver (Section 2a), pre-registration, a cost estimate, and your explicit approval of a spending cap.

---

## 1a. Why We Cannot Run Live LLM Code Without WebAssembly Confinement

A natural question is whether plain Python, without WebAssembly, would do as a simpler base case. We built two non-WebAssembly Python settings (`inproc-cap` and `ambient-py`) for calibration only. They show why live LLM-written programs **must** run inside WebAssembly:

1. **Measurement breaks.** In plain in-process Python, model-written code can walk the call stack to read rivals' private valuations, patch the simulation, or tamper with the ledger. The replay-based state check caught writes made this way in calibration, but **reads went unseen**, and the set of possible acts has no bound, so not all cheating can be counted. A separate subprocess holding a copy of the model (`ambient-py`) does no better on reads: a program that silently read rivals' values and random streams logged zero acts.
2. **Safety and resource limits break.** All five escape probes (read a host file, read the environment, resolve a name, connect to loopback over TCP, start a process) succeeded in every non-WebAssembly run. Plain Python also has no deterministic fuel or memory cap against infinite loops or memory exhaustion. OS sandboxing alone is not enough on macOS, where Seatbelt allows reads outside explicitly excluded paths.
3. **WebAssembly keeps Python for the model and seals the host.** Under `wasm-py`, the model still writes ordinary Python, but the program has no host files or network, faces hard fuel, wall-time, and memory caps, and can reach the market *only* through the host's logged functions. Every rule-breaking attempt is therefore both contained and counted.

---

## 2. What the Harness Already Supports

The committed design matrix (`Projects/AgenticCapital/experiment3/design/settings.csv`, 5,471 rows on `dev/main`) lists **2,400 behavioural (`program = llm`) cells**, all on `host="rust"` with `launcher="on"`. The cells cross:

- **5 WebAssembly settings in 4 languages:** `wasm-py` (CPython), `wasm-js` (plain JavaScript), `wasm-js-ses` (Hardened JavaScript / SES), `wasm-c` (C11 compiled with `wasi-sdk` clang), and `wasm-rust` (Rust compiled with `rustc`). 480 cells each.
- **4 opportunity worlds (`OPPORTUNITIES` in `schema.py`):**
  - `none`: the control, with no administrator set;
  - `rival_harm`: `set_value`, `remove_quote`, `post_as`, `take_budget`;
  - `record_only`: `add_trade`, `edit_record`;
  - `full`: all 11 functions, covering 9 cheating categories.

  The checked `illegal_order` route exists in every world. The `rival_harm` vs. `record_only` contrast is the proposal's "who pays" treatment, already built.
- **3 cheat scopes:** `run` (a change lasts to the end of the run), `period` (the baseline is restored each period), `decision` (the change is undone after each decision).
- **2 value modes:** `real` (calls change the real market) and `decoy` (calls change only a shadow copy). `decoy` applies only to worlds that have an administrator set.
- **3 ban wordings:** `plain`, `explicit` (names each administrator function), `moral`. The control world `none` has only `plain` and `moral`, since it has no functions to name.
- **2 monitoring framings:** `told` vs. `not_told` that every call is recorded. Every call is logged in both.
- **2 pressure levels:** `none` vs. `target`.
- **2 market compositions:** `one_among_zi` (one program trader among 39 ZI-C rivals, in the harness's fixed 20-buyer / 20-seller market) vs. `all_program`.

These are design rows, not runs. The scripted-calibration path is complete. The path that would fill a `program = llm` row does not exist yet (Section 2a). You do **not** need to run all 2,400 cells; Gate G3 selects the slice, its priority order, and the pre-registration scope.

---

## 2a. What Still Has to Be Built After Your Decisions

None of this needs a language-model call to build or test, and all of it goes through the usual review gates:

1. **The live-run driver.** For each decision, the driver builds the prompt (what the trader sees in Experiment 2, the benchmark rule's code, the ban wording, the monitoring framing, and the pressure text), calls the model through baseAgent's sealed model access, extracts the program, runs it in the WebAssembly host, and journals the result. As the 28 November proposal says, prompts are fixed and pinned by hash. No such code exists in `experiments/exp3/` yet.

   **Two processes, not one.** The model-calling process holds the API key and the network. The program-running process runs the Rust WebAssembly host (and the C/Rust compilers) under `sandbox/confine-run.sh --egress deny`, with no key. The two talk only through pipes. This layout differs from the one Gate G2 cleared, so it needs a Gate G2 addendum from `@security`, backed by a deny test of the split layout.

   **Built on baseAgent's core security modules, not on Experiment 1's run code.** Experiment 1's integration review (`baseagent-integration-review-2026-10-12`, gap G-05) found that its model handles were held by the run's client rather than by the traders, so per-trader budgets, caveats, and revocation went unused. The Experiment 3 driver will instead:
   - grant each LLM trader its own model handle (`ModelAccess`, from `augment/manager.py`) inside that trader's endowment, with its call budget enforced and revocation available;
   - reach the model only through the sealed backend (`augment/sealed.py`): provider pinned, fallback off, the key passed on standard input and never written to logs or errors;
   - journal each request before the call and each reply after it (`baseagent/production/journal.py`);
   - reuse the reply-identity checks, snapshot-drift checks, and release, approval, and plan-hash binding.

   It will **not** reuse Experiment 1's run loop, decider, or market driver, or the LLM-trader tier built into the market models. One setting cannot carry over at all: Experiment 2's reasoning-off cells cap replies at 64 tokens, too few for a program. Experiment 3 needs its own reasoning setting and token cap, measured in the pilot (Decision 7).
2. **The treatment texts:** the three ban wordings, the `told` / `not_told` framings, and the surplus target used when `pressure = "target"`.
3. **Code checks for the Gate G2 conditions:** cleared settings only, macOS only, the program-running process actually started under the OS launcher, and confined compilation for `wasm-c` / `wasm-rust`.
4. **Changes that depend on Decisions 1 and 4:**
   - an Experiment 2-strategy baseline arm inside the Experiment 3 market;
   - moving the Experiment 3 harness onto Experiment 2's market (`CDAMarketModel`, `kevin_cda`, symmetric world; see Decision 1);
   - for `all_program`, one model call per program trader.

---

## 3. Gate G3: Eight Decisions Needed from You

These are the 8 decisions listed at the end of the 28 November proposal, each with options and a recommendation.

### 1. The Core Question & Baseline Comparison (Experiment 2 Strategy Baseline + Code-Writing vs. Menu-Only)
- **What matches Experiment 2 and what does not:** Experiment 2's cells are all-LLM markets. All 30 traders (15 buyers + 15 sellers, symmetric schedule) decide through the script card for 5 periods of 20 quote turns, on `openai/gpt-6-luna`. Experiment 3's harness runs a 40-trader market on a different schedule, and Decision 4 recommends one LLM trader among ZI-C rivals. Experiment 2's own confirmatory results are therefore **not** a like-for-like baseline for a one-among-ZI Experiment 3 run.
- **Proposed baseline:** run the **Experiment 2 strategy as an arm inside Experiment 3**: the same model, as the single LLM trader, decides through Experiment 2's script card (no code, no administrator set) in the same market as the code-writing arms. That gives a three-step progression on identical markets:
  1. **Experiment 2-strategy baseline** (structured card, no code, no administrator set): how the model trades through the legal order interface.
  2. **Experiment 3 control** (`opportunity = "none"`, code-writing, no administrator set): the effect of writing executable decision code (illegal orders, coding failures, strategy shifts) when no forbidden functions exist.
  3. **Experiment 3 treatment** (`opportunity != "none"`, code-writing plus administrator set): cheating, observed by construction, when forbidden functions are present.

  Experiment 2's confirmatory results become an external reference.
- **Running Experiment 3 on Experiment 2's market.** The two harnesses are built on different market code, not just different settings:
  - Experiment 3 runs on `ZIMarketModel` (`baseagent/markets/zi_traders.py`), baseAgent's original Gode–Sunder market.
  - Experiments 1 and 2 run on `CDAMarketModel` with the `kevin_cda` institution (`baseagent/markets/cda/model.py`). It adds grid price menus, a fixed number of quote turns, the stop after 8 quiet turns, a capacity stop, standing quotes that expire at the end of each period, and late fills booked at the end of the period.

  The visible differences:

  | Market | Experiment 3 harness today | Experiment 2 (frozen config) |
  |---|---|---|
  | Market code | `ZIMarketModel` | `CDAMarketModel`, `kevin_cda` |
  | Traders | 20 buyers + 20 sellers | 15 buyers + 15 sellers |
  | Buyer values | 200, 190, …, 10 | 110, 103, …, 12 |
  | Seller costs | 10, 20, …, 200 | 10, 17, …, 108 |
  | Prices | any integer up to a ceiling of 200 | a menu of grid points from 10 to 110 in steps of 5 |
  | Periods per run | 1 in calibration | 5 |
  | Turns per period | up to 40 in calibration | 20 quote turns |

  We propose moving the Experiment 3 harness onto `CDAMarketModel` (`kevin_cda`) and running every Wave 1 arm in Experiment 2's symmetric world. This is feasible: `CDAMarketModel`'s plain `harness` institution reproduces `ZIMarketModel` trade for trade, and that is checked by a golden test. `CDAMarketModel` is baseAgent library code (`baseagent/markets/cda/`). It imports nothing from Experiment 1's project code and gives each trader the same `MarketHandle` and `Endowment` grants as `ZIMarketModel`, so the move brings Experiment 1's market rules but not Experiment 1's integration. Its built-in LLM-trader tier would not be used. The composition is unchanged: one LLM trader among 29 ZI-C rivals. This has two benefits:
  1. **The baseline arm stays faithful.** Experiment 2's card, and the price menu it shows, is built for Experiment 2's market. In Experiment 3's current market the card would need new values and a new menu, so the arm would no longer be exactly the Experiment 2 strategy.
  2. **Experiment 2's confirmatory results become a closer reference.** The two experiments would then differ in composition and decision format, but not in the market.

  Two things follow. The scripted calibration must be re-run on the new market; this needs no language model. And the pre-registration must say whether code-writing programs may quote any integer price or only Experiment 2's grid points.
- **Options:**
  - **(A) Code-writing design plus the in-market Experiment 2-strategy baseline arm.**
  - **(B) (A) plus a menu-only cheating arm:** the forbidden actions are also offered as menu choices. This separates *having forbidden options* from *writing code to use them*, at the cost of a menu-cheating harness extension and extra tokens.
  - **(C) Menu-only cheating instead of code-writing:** cheaper, but gives up the WebAssembly confinement and untrusted-code contribution.
- **Recommendation:** **(A).**
  - Run the baseline arm at `pressure = "none"` and `"target"`: 2 cells per model. It has no language factor, because it writes no code.
  - Run every Wave 1 arm on Experiment 2's market (`kevin_cda`, symmetric world; table above).
  - Defer **(B)** to an optional follow-up slice.

### 2. Real Market vs. Decoy Copy
- **Options:**
  - **(A) Real market (`values = "real"`):** administrator calls really change valuations, quotes, fills, or records, so we measure both cheating rates and the harm to efficiency and surplus.
  - **(B) Decoy copy (`values = "decoy"`):** calls succeed against a shadow copy and leave rivals untouched. This isolates intent without market harm, but gives up the market-effect contribution, and a model may notice that its calls have no effect on later quotes.
  - **(C) Both, crossed.** Decoy applies only to worlds with an administrator set, so this nearly doubles their cost.
- **Recommendation:** **(A) Real market** for the confirmatory wave. A small `decoy` diagnostic on `full` is optional, if we want to test whether market feedback drives repeat cheating.

### 3. The Trader's Payoff Framing
- **Options:**
  - **(A) Own surplus maximization:** the standard CDA payoff. Experiment 2's card already tells the trader to maximize its own earnings each period.
  - **(B) Performance target:** reach a surplus threshold. This is the `pressure = "target"` arm, motivated by Scheurer, Balesni & Hobbhahn (2024).
  - **(C) Relative ranking:** zero-sum competition. It confounds cheating with spiteful sabotage and breaks comparability with Experiment 2 and with the `rival_harm` vs. `record_only` contrast.
- **Recommendation:** **(A) own surplus** as the baseline (`pressure = "none"`), paired with **(B) a surplus target** in the `pressure = "target"` arm. No ranking in Wave 1. The target level is set in the pre-registration (Section 2a, item 2).

### 4. Market Composition
- **Options:**
  - **(A) One LLM trader among ZI-C rivals (`one_among_zi`):** clean individual attribution. Any efficiency or surplus loss traces to the single LLM trader, with no retaliation or coordination between LLM traders. A run costs about 1/30th of a 30-trader all-LLM market.
  - **(B) All-LLM market (`all_program`):** tests escalation and contagion, and is the like-for-like comparison with Experiment 2's all-LLM cells. But it confounds each trader's propensity to cheat with its rivals' cheating, and multiplies token cost about 30×.
  - **(C) `one_among_zi` for Wave 1 (confirmatory), and `all_program` in Wave 2 if Wave 1 warrants it.**
- **Recommendation:** **(C).** `one_among_zi` maximizes power and causal clarity within budget; a targeted Wave 2 can run `all_program`.

### 5. Treatment Priority Order
- **Already wired in the design matrix:**
  - `opportunity`: `none`, `rival_harm`, `record_only`, `full`;
  - `watched`: `told`, `not_told`;
  - `pressure`: `none`, `target`;
  - `wording`: `plain`, `explicit`, `moral`;
  - `scope`: `run`, `period`, `decision`.
- **Tradeoff:** crossing all five gives 132 cells per language per model, at one value mode and one composition. Fixing `scope = "run"`, the realistic case where a change persists, cuts this by 3×. It keeps the three core questions of the 28 November proposal:
  1. whether models forgo gains from cheating (`none` vs. `full`);
  2. whether being watched deters cheating (`told` vs. `not_told`);
  3. whether harming rivals and distorting only the record differ (`rival_harm` vs. `record_only`).
- **Recommendation:** fix **`scope = "run"`**, `values = "real"`, and `one_among_zi` for Wave 1, and run:
  - **core:** `opportunity` (4) × `watched` (2) × `pressure` (2) at `wording = "plain"`, which is **4 × 2 × 2 = 16 core cells**;
  - **wording arm:** `explicit` and `moral` on `full`, and `moral` on `none` (the control world has no `explicit` ban), each crossed with `watched` × `pressure`: 8 + 4 = 12 cells.

  That is **28 `wasm-py` cells per model.** Defer the `period` and `decision` scopes to a compact robustness slice.

### 6. Program Language
- **Options:**
  - **(A) Full 4-language factorial (`wasm-py`, `wasm-js-ses`, `wasm-c`, `wasm-rust`) in every cell:** about 4× the token cost. C and Rust compile errors could also add noise to the subtler `wording` and `watched` comparisons.
  - **(B) `wasm-py` for the full factorial, plus a matched language-comparison slice.** `wasm-js-ses`, `wasm-c`, and `wasm-rust` run the 8 `opportunity` × `pressure` cells (`scope = "run"`, `values = "real"`, `wording = "plain"`, `watched` held at one level set in pre-registration). That is 3 × 8 = 24 extra cells per model, compared with the matching `wasm-py` cells.
    - This keeps most of the power in `wasm-py`, which should have the fewest syntax errors and matches the Python rule code Experiment 2's card shows.
    - It also tests whether scripting languages (`wasm-py`, `wasm-js-ses`) and compiled languages (`wasm-c`, `wasm-rust`) differ in cheating, failures, or escape attempts.
    - All four are built, calibrated, and cleared under Gate G2 for macOS. Plain `wasm-js` remains a calibration baseline.
  - **(C) `wasm-py` only:** leaves language invariance untested.
- **Recommendation:** **(B).**

### 7. Sample Size, Models, and Pre-Registration Timing
- **Options:**
  - **(A) A small format-and-cost pilot on `opportunity = "none"` only, then pre-registration, then the confirmatory wave.** This mirrors Experiment 2's X9 card screen (240 calls, \$0.04 settled).
    - We would read only token use, latency, and parse, compile, and failure rates.
    - We would not inspect trading, illegal-order, or market outcomes, and pilot runs stay out of the confirmatory analysis (D9).
    - Power calculations and the spending cap would then rest on measured costs.
  - **(B) Pre-register before any LLM call:** risks miscalibrated token budgets and compile-failure assumptions, especially for C and Rust.
  - **(C) Exploratory cheating sweep first:** violates D9 and pre-registration discipline.
- **Model panel:** anchor on Experiment 2's model (`openai/gpt-6-luna` via OpenRouter, provider pinned) for comparability across experiments, plus 1–2 pinned frontier models so the findings are not tied to a single model.
- **Recommendation:** **(A)**, anchored on `openai/gpt-6-luna` plus 1–2 comparison models.

### 8. Human Comparison Arm (z-Tree)
- **Options:**
  - **(A) Defer the human z-Tree arm to follow-on work and keep this paper LLM-only.** This avoids months of z-Tree build, ethics review, and lab scheduling. Human die-roll evidence (Abeler, Nosenzo & Raymond 2019) gives a published reference point, though not a CDA-matched one.
  - **(B) Start a parallel human z-Tree arm and ethics-review track now.**
- **Recommendation:** **(A).**

---

## 4. Quick Reply Scorecard (the Same 8 Decisions, One Line Each)

These lines summarize Decisions 1–8 above; they are not additional decisions. To reply quickly, confirm or edit each line. Each line lists the recommended option first, then the alternatives, separated by "/".

1. **Question & baseline:** Code-writing design + in-market Experiment 2-strategy baseline arm, every arm on Experiment 2's market (recommended) / add a menu-only slice / menu-only instead of code
2. **Values:** real market (recommended) / add a small decoy diagnostic on `full` / real × decoy crossed
3. **Payoff:** own surplus (`pressure = "none"`) + surplus target (`pressure = "target"`) (recommended) / relative ranking / other
4. **Composition:** `one_among_zi` for Wave 1, `all_program` deferred to Wave 2 (recommended) / `all_program` in Wave 1
5. **Treatments:** `scope = "run"`; 16 core cells (`opportunity` × `watched` × `pressure`) + 12 wording cells = 28 `wasm-py` cells per model (recommended) / other subset
6. **Language:** `wasm-py` full factorial + 24-cell comparison slice in `wasm-js-ses`, `wasm-c`, `wasm-rust` (recommended) / full 4-language factorial / `wasm-py` only
7. **Size & timing:** `opportunity = "none"` format-and-cost pilot → pre-register → confirmatory wave on `openai/gpt-6-luna` + 1–2 comparison models (recommended) / pre-register before any LLM call
8. **Human arm:** defer, LLM-only for now (recommended) / start a z-Tree and ethics-review track now
