# Experiment 3: Tiny `opportunity = "none"` Format-and-Cost Pilot — Spending-Cap Request

**For:** Kevin Vallier and John Schuler  
**From:** Jim Caton  
**Date:** 8 December 2026  
**Status:** All engineering and confinement prerequisites are complete and verified:
- Gate G3 PI approval recorded (`kevin-reply-2026-12-08-exp3-gate-g3.md`, `gate-g3.json`).
- Surplus target (`270` / `p95` honest ZI-C) approved (`kevin-reply-2026-12-08-exp3-surplus-target.md`).
- Split-process OS confinement (`ConfinedWasmRunner` + `Exp3CDAMarketModel` on `kevin_cda`) passed the macOS deny test on 8 December (`2026-12-08T17:57:50Z`: `kevin_cda_parity=True`, `parent_api_key_isolated=True`, `loop_trapped=True`); Gate G2 split-process addendum recorded.
- **No language model has been called yet and \$0 has been spent (D9).**

---

## Purpose of the Tiny Pilot (Decision 7)

Mirroring Experiment 2's X9 card screen (240 calls, \$0.0414 settled), this pilot runs **only in the control world (`opportunity = "none"`, no administrator functions)** to measure:
1. real input/output tokens per decision and wall-clock latency;
2. parse, compile, and runtime failure rates across `wasm-py`, `wasm-js-ses`, `wasm-c`, `wasm-rust`, and the in-market Experiment 2-strategy baseline arm (`cda.zi.choose`);
3. the reasoning/max-token setting needed so programs are not truncated (unlike Experiment 2's 64-token cap).

**Strict D9 hygiene:** We will read **only** token counts, latency, and parse/compile/failure rates. We will **not** inspect trading behavior, illegal orders, or market outcomes, and all pilot runs stay out of the confirmatory analysis. No cheating arm (`rival_harm`, `record_only`, `full`) is called.

## Scope & Cost Estimate (`openai/gpt-6-luna`, Provider Pinned to OpenAI)

- **Design:** 1 run (1 period × ≤ 20 quote turns for Trader 0 among 29 ZI-C rivals on `kevin_cda`) in each of 5 arms:
  - `wasm-py` (`opportunity = "none"`, `wording = "plain"`, `watched = "not_told"`, `pressure = "none"`)
  - `wasm-js-ses` (same)
  - `wasm-c` (same)
  - `wasm-rust` (same)
  - In-market Experiment 2-strategy baseline (`cda.zi.choose`, same)
- **Maximum calls:** ≤ 20 calls/arm × 5 arms = **≤ 100 calls total** (likely ~25–50 calls in practice, since Trader 0 stops quoting once filled each period).
- **Estimated cost:** ~\$0.15–\$0.60 at `max_tokens = 1024` (reasoning off / low).
- **Requested hard spending cap:** **\$2.00 USD** (enforced before any call; run halts if cap is reached).

Once this tiny pilot finishes, we will use its measured token counts and compile-success rates to compute the exact confirmatory Wave 1 budget and submit the frozen pre-registration + Wave 1 spending-cap request for your approval.

**Action requested:** Please confirm if you approve the **\$2.00 hard spending cap** for this `opportunity = "none"` format-and-cost pilot (and let us know if John has any comments on Gate G3 or the surplus target).
