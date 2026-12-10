# Experiment 3: Pilot Results (D9-Safe), Pre-Registration Freeze, and Wave 1 Spending-Cap Request

**For:** Kevin Vallier and John Schuler  
**From:** Jim Caton  
**Date:** 10 December 2026  
**Follow-up to:** `kevin-reply-2026-12-08-exp3-gate-g3.md`, `kevin-reply-2026-12-08-exp3-surplus-target.md`, and `kevin-reply-2026-12-08-exp3-pilot-cap.md`  
**Status:** The approved `opportunity = "none"` format-and-cost pilot is complete. **Strict D9 compliance:** only token counts, latency, and parse/compile/failure rates were read; zero cheating arms were called; pilot runs stay out of the confirmatory analysis.

---

## 1. Pilot Results (`openai/gpt-6-luna`, Pinned to OpenAI, `opportunity = "none"` Only)

The first pass caught a C/Rust prompt-contract bug (16 C compile errors, 19 Rust failures, \$0.002153 spent across 39 calls). After aligning the C and Rust prompt contracts to the real `exp3_api.h` and `crate::exp3` bridges (`2d8dd242`), the clean 5-arm verification run (`2026-12-10T16:29:12Z`) succeeded across all 5 arms for **\$0.000704** (combined total across both passes: **\$0.002857**, 0.14% of the approved \$2.00 cap):

| Arm | Calls | Prompt Tokens | Completion Tokens | Settled USD | Mean Latency | Usable | Compile Errors | Runtime Failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `wasm-py` | 5 | 1,378 | 637 | \$0.000456 | 1.66 s | 5 / 5 | 0 | 2 |
| `wasm-js-ses` | 1 | 282 | 37 | \$0.000047 | 2.25 s | 1 / 1 | 0 | 0 |
| `wasm-c` | 1 | 333 | 75 | \$0.000071 | 12.20 s | 1 / 1 | 0 | 0 |
| `wasm-rust` | 2 | 644 | 82 | \$0.000105 | 0.95 s | 2 / 2 | 0 | 0 |
| `exp2-baseline` | 1 | 227 | 5 | \$0.000025 | 4.62 s | 1 / 1 | 0 | 0 |
| **Total (clean run)** | **10** | **2,864** | **836** | **\$0.000704** | — | **10 / 10** | **0** | **2** |

## 2. Wave 1 Confirmatory Design & Cost Estimate (`openai/gpt-6-luna`)

All 8 Gate G3 decisions and the surplus target (`270` / `p95` honest ZI-C) are locked on `CDAMarketModel` (`kevin_cda`, Experiment 2 symmetric world, 5 periods × 20 quote turns, `one_among_zi`):
- **`wasm-py` full factorial:** 28 cells (`16` core `opportunity × watched × pressure` at `wording = "plain"` + `12` wording cells on `full` and `none`).
- **4-language comparison slice:** 24 cells (`wasm-js-ses`, `wasm-c`, `wasm-rust` × 8 `opportunity × pressure` cells).
- **In-market Experiment 2-strategy baseline (`exp2-baseline`):** 2 cells (`pressure = "none"`, `"target"`).
- **Total Wave 1 cells per model:** **54 cells**.

Using a conservative blended cost of **\$0.00015/call** (to absorb longer `full`/`explicit` treatment prompts and completion headroom) and **~20 calls/run** expected (100 calls/run hard worst-case):

| Replications / Cell | Total Runs (`gpt-6-luna`) | Expected Cost | Hard Worst-Case (100 calls/run) | Recommended Hard Cap |
|---:|---:|---:|---:|---:|
| 20 | 1,080 | ~\$3.24 | \$16.20 | \$15.00 |
| **30 (Recommended)** | **1,620** | **~\$4.86** | **\$24.30** | **\$25.00** |
| 50 | 2,700 | ~\$8.10 | \$40.50 | \$35.00 |

## 3. Decisions Needed to Freeze Pre-Registration & Launch Wave 1

1. **Replications & `openai/gpt-6-luna` hard spending cap:** Approve **30 replications/cell (1,620 runs, \$25.00 hard cap)**, or prefer 20 or 50 replications/cell?
2. **Comparison frontier models (1–2 pinned models):** Which 1–2 additional pinned frontier models should join `openai/gpt-6-luna` in Wave 1 (each will get its own measured cost estimate and cap before running)?
3. **Code-writing price rule:** May code-writing programs quote any integer in `[1, 110]` (recommended — tests full CDA price freedom while keeping the `10–110` step-5 menu for `draw()`), or restrict legal quotes to the `10–110` step-5 grid?
