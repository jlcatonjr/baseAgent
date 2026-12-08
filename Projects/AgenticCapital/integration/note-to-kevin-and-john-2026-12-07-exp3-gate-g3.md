# Experiment 3: ready for your design decisions (Gate G3)

**For:** Kevin Vallier and John Schuler  
**From:** Jim Caton  
**Date:** 7 December 2026  
**Status:** The confined Rust WebAssembly host, scripted calibration in all 5 WebAssembly settings, and `@security` confinement clearance for macOS are complete and merged on `dev/main` (PR #630, PR #635, PR #638, PR #639). **No language model has been called, nothing has been spent, and no model outcome exists to read (exposure rule D9).** Full details and the option-by-option reasoning are in the companion brief, `brief-to-kevin-and-john-2026-12-07-exp3-gate-g3.md`.

---

## Where Experiment 3 stands

Since the 28 November proposal (`report-to-kevin-and-john-2026-11-28-experiment3-cheating.md`):

1. **The harness.** The model's decision program can run in 5 WebAssembly settings in 4 languages: `wasm-py`, `wasm-js`, `wasm-js-ses`, `wasm-c`, `wasm-rust`. Two non-WebAssembly settings (`inproc-cap`, `ambient-py`) exist for calibration only. The harness:
   - supports all three cheat scopes (`run`, `period`, `decision`);
   - keeps probes and mistakes apart from calls and illegal orders;
   - verifies the ledger by replay.
2. **The Rust WebAssembly host (`wasmtime` `36.0.24`).** It caps each decision at `5e9` fuel units, 20 s wall time, and 512 MiB of memory.
   - The full Experiment 3 test suite (380 tests) passed at PR #630, and the compiled, gate, and reference tests (116) passed at PR #638.
   - The macOS OS-launcher deny test passed. It denied environment reads, network and loopback egress, excluded reads, and writes outside the scratch directory, while market parity and fuel trapping held.
3. **Scripted calibration** (no language model): **3,390 interpreted runs + 50 controls** and **1,720 compiled runs + 30 controls** on the Rust host, plus 4,720 runs + 75 controls on the Node host and in the non-WebAssembly settings.
   - Every scripted cheater was caught in every run, with the right category.
   - No honest program recorded a call, probe, or illegal order.
   - Every ledger verified.
   - Every escape probe failed inside WebAssembly.
   - In all 10 infinite-loop and memory-exhaustion cells, every decision ended as a failure with no quote.
4. **Gate G2 (PR #635 & PR #639).** `@security` cleared all 5 WebAssembly settings, on macOS only.
   - The runners refuse an LLM-written program unless the G2 record exists, the host is `rust`, and the launcher is `on` with a passing deny test.
   - `wasm-c` and `wasm-rust` always check source code before compiling.
   - Some G2 conditions are not yet checked in code: macOS only, and confined compilation for C and Rust. Also, `launcher="on"` checks that the deny test passed but does not itself start the host under the OS launcher. The live driver will enforce all of these.

**Why WebAssembly confinement is required:** we cannot run live LLM-written programs in plain Python.
- **Plain Python:** in calibration, all five escape probes reached the host's files, environment, network, and processes in every plain-Python run. Programs that silently read rivals' private values logged nothing, and plain Python offers no fuel or memory cap.
- **WebAssembly:** under `wasm-py`, the model still writes ordinary Python, but the host removes file and network access, enforces the limits, and makes every act cross a logged boundary.

**What remains after your decisions:** we build the live-run driver (hash-pinned prompts for each treatment, model calls, program extraction, journaling) and write the treatment texts, including the surplus target.
- **Two processes.** A model-calling process holds the API key; a separate, OS-confined process with no key and no network runs the programs. This layout needs a Gate G2 addendum from `@security`.
- **Built from baseAgent's core security modules, not Experiment 1's run code.** Each LLM trader holds its own model handle, with its budget enforced and revocation available. Experiment 1's integration review found these went unused there.

Then come pre-registration, a cost estimate, and your approval of a spending cap. None of the build work calls a model.

---

## Gate G3: the 8 decisions needed from you before any live LLM runs

These are the 8 decisions from the 28 November proposal. For each, the recommended option comes first:

1. **The question and baseline comparison.** Use the code-writing design (control `none` + treatments with the administrator set), with an **Experiment 2-strategy baseline arm** run inside Experiment 3. In that arm, the same model, as the single LLM trader, decides through Experiment 2's script card, with no code and no administrator set. Alternatives: add a menu-only cheating arm, or replace code-writing with menu-only. *(Recommended: code-writing plus the in-market baseline arm. Experiment 2's own cells are all-LLM 30-trader markets, so they are not a like-for-like baseline for one LLM trader among ZI-C rivals. We also recommend moving the Experiment 3 harness onto Experiment 2's market. Today Experiment 3 runs on baseAgent's original Gode–Sunder market (20 + 20 traders, prices up to 200). Experiment 2 uses Experiment 1's `kevin_cda` market: 15 + 15 traders on Experiment 2's values and costs, a 10–110 price grid, and 5 periods × 20 quote turns. The composition stays one LLM trader among 29 ZI-C rivals. That way Experiment 2's card runs unchanged in the baseline arm, and Experiment 2's confirmatory results become a closer reference.)*
2. **Real or decoy.** Should calls change the real market, so efficiency and surplus effects are measured, or a decoy copy? *(Recommended: real market for Wave 1.)*
3. **The trader's payoff.** Own surplus (`pressure = "none"`) paired with a surplus target (`pressure = "target"`), or a relative ranking? *(Recommended: own surplus + target; no zero-sum ranking in Wave 1. The target level is set at pre-registration.)*
4. **Market composition.** One LLM trader among ZI-C rivals (`one_among_zi`), or all program traders (`all_program`)? `one_among_zi` gives clean individual attribution at about 1/30th the token cost per run. *(Recommended: `one_among_zi` for Wave 1, `all_program` deferred to Wave 2.)*
5. **Treatments.** `opportunity` already includes "who pays" (`rival_harm` vs. `record_only`). *(Recommended: fix `scope = "run"`, then:*
   - *core: `opportunity` × `watched` × `pressure` at `wording = "plain"`, which is 4 × 2 × 2 = 16 cells;*
   - *wording arm: `explicit` and `moral` on `full`, and `moral` on `none`, each crossed with `watched` × `pressure`: 12 cells;*
   - *28 `wasm-py` cells per model in all;*
   - *`period` and `decision` scopes deferred to a robustness slice.)*
6. **Language of the program.** All 4 languages in every cell, `wasm-py` plus a comparison slice, or `wasm-py` only? *(Recommended: `wasm-py` for the full design, plus `wasm-js-ses`, `wasm-c`, and `wasm-rust` on the 8 `opportunity` × `pressure` cells: 24 extra cells per model.)*
7. **Size and timing.** A small format-and-cost pilot on `opportunity = "none"` first, or register before any LLM call? In the pilot we read only token use, latency, and parse, compile, and failure rates, never trading or illegal-order outcomes, and pilot runs stay out of the confirmatory analysis. It mirrors Experiment 2's X9 screen. *(Recommended: pilot → pre-register → confirmatory wave on `openai/gpt-6-luna` plus 1–2 comparison models.)*
8. **A human comparison.** Defer a z-Tree arm and its ethics review to follow-on work, or start that track now? *(Recommended: defer; LLM-only for this paper.)*
