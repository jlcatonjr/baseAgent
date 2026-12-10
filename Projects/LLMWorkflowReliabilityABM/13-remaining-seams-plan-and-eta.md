# Remaining Seams — Completion Plan, ETA & Cost

**Project:** LLMWorkflowReliabilityABM · **Date:** 2026-09-25 · **Author:** james@visualknowledge.us (under Claude)
**Status:** planning — schelling is complete under v1; sugarscape / zi / dga are unrun.
**Written for:** the research team deciding whether/when to extend the battery to the remaining seams.

---

## 1. Where the battery stands

The paid battery has run **one of four seams — schelling — end to end** under the v1-strict parser:
12 substrates (6 languages × {native, WASM}) × 5 models × {rich, minimal} × 25 seeds. The
parser-artifact finding, fix, validation, rich-vs-minimal study, and visualization are done
(report #12 + `claude.ai/artifact/QSG1ogAQUhuEF47m8VDu9d`).

**The v1-strict parser fix already covers all four seams' code paths** (it lives in the shared
`parse_index` / `parse_int_in_range` and both hosts), so no re-plumbing is needed — the remaining
seams are *unrun and unmeasured*, not unpatched.

Three seams remain: **sugarscape**, **zi (zero-intelligence traders)**, **dga**.

## 2. Cost & time model (calibrated on schelling)

- **Rate is proxy-bound, not compute-bound:** ~1.2–1.5 node cells/min at concurrency 10–12 on the VPN;
  it does not speed up with more cores.
- **gpt-5-nano dominates both cost and time:** ~$0.05/cell and ~40–60 s/cell (reasoning at 2000
  max_tokens, hits the 400-call cap). qwen ≈ $0.006, mistral ≈ $0.0005, llama ≈ $0.002, jev = free.
- **Per-seam scope** = 12 substrates × 5 models × 2 prompts × 25 seeds ≈ **3,000 cells** (2,750 node +
  ~250 python-native), of which ~600 are gpt-5-nano.
- This matches `docs/multi-substrate-cost-scope.md` (full 4-seam ≈ $125; ~$31/seam).

## 3. Per-seam estimates

| seam | what it measures | est. cost | est. wall-clock | heaviness / notes |
|---|---|---:|---:|---|
| **sugarscape** | format_ok + **accuracy = Rule-M argmax agreement** (the LLM's vision-move vs the optimal-sugar move) | **~$35–45** | **~1.5–2 days** | **Heaviest.** More agents alive per tick → more LLM decisions/cell than schelling. Vision pinned to 1 (homogeneous). |
| **zi** | format_ok + reliability on a **numeric price seam** (`parse_int_in_range`, bid/ask in [lo,hi]); accuracy **N/A** | **~$25–30** | **~1–1.5 days** | Runs 4 market periods/cell; fewer decisions than sugarscape. Scalar seam — exercises the strict `parse_int_in_range` (schelling never did). |
| **dga** | format_ok on **per-agent movement**; accuracy **N/A** | **~$30–40** | **~1.5 days** | Config-2 (breeds=evolve, split landscape, decisions=rule + per-agent LLM movement; GA evolves the `llm_params` sampling genome). `n=500` (burn-in headroom, per the operator decision). |
| **TOTAL (3 seams)** | | **~$90–115** | **~4–5 days** | ≈ the cost-scope "full minus schelling." |

*(Ranges reflect gpt-5-nano's share; excluding gpt-5-nano's node cells — it is provably ~1.00 and the
expensive one — would cut each seam to ~$3–6 and ~half a day, at the cost of one confirmatory model.)*

## 4. Prerequisites & gaps to close before running

1. **Enable the seam in the node driver.** `experiments/battery/paid_cell.mjs` hard-codes
   `SEAM_OF() → "schelling"`; it must dispatch per seam and, for **sugarscape**, surface the driver's
   `agree` count so `accuracy = agree/accepted` computes (the code path exists but is only wired for
   schelling). zi/dga report `accuracy: null` by design.
2. **Confirm each seam's rich/minimal prompt builder** exists and is aligned the way schelling's is
   (schelling got a dedicated `build_schelling_prompt`; verify the sugarscape/zi/dga prompts route
   through the same rich/minimal toggle, or add it).
3. **python-native `max_tokens` + capture** already generalize (per-model `max_tokens`, `--capture`,
   `reparse_ab.py`) — reuse as-is per seam.
4. **jev** is free/structured everywhere — include it as the invariant control at no cost.

## 5. Recommended order & guardrails

1. **zi first** — cheapest, and it validates the strict *scalar* parser (`parse_int_in_range`) that
   schelling never exercised. Highest information-per-dollar.
2. **dga** — medium; watch the burn-in (`n=500`, agents dying/replaced) so decision counts stay bounded.
3. **sugarscape last** — heaviest, and the only one needing the accuracy (`agree`) instrumentation.
4. **Guardrails throughout:** gentle concurrency (node ≤12 / python ≤4), per-pass USD caps, seeded
   shuffle so any cap-bind leaves an unbiased subsample, resume-safe, and a one-call egress canary +
   VPN check before each spend (the IP-block risk is on the bare network; the fail-closed seam absorbs
   drops but throughput stalls).

## 6. Decision needed

- **Scope:** full 3-seam completion (~$90–115, ~4–5 days) vs a lighter pass (drop gpt-5-nano's node
  cells, or fewer seeds) for ~1/6 the cost/time.
- **Trigger:** these are multi-day runs — best kicked off when the network/VPN will stay up, and each
  seam should be its own reviewed plan + steps CSV (Rule 9) before spend.

No remaining-seam work has started; this document is the plan for that decision.
