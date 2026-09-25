# 10 · DGA remediation — per-agent LLM movement with the GA evolving the LLM parameters (Config 2)

**Date:** 2026-09-21 · **Author:** Claude (Opus 4.8, ResearchTeam) · **Status:** implemented + stub-validated (zero spend); LIVE spend gated on the @security condition-verification below
**Plan:** `tmp/by-week/2026-W38/dga-per-agent-llm-remediation.plan.md` (+ `.steps.csv`)

## What changed and why

The earlier DGA in-loop integration was **wrong**: the LLM was the *population-level operator-controller*
(≈3 calls/sim, doc 09), not a participant in each agent's decisions. The operator directive was that the
LLM must be involved in **each decision an individual agent makes**, and then — critically — that we
**keep the GA evaluation** and use it to **test a variety of LLM parameters, treated programmatically,
that converge to the best-performing values.**

That reframes a separate "screen-then-sample" parameter study into an **evolutionary hyperparameter
search**: the distributed GA carries the LLM **sampling parameters** as heritable genome traits.

## Design (Config 2) — the GA evolves the LLM parameters

| Piece | Decision |
|---|---|
| Breed | **`breeds="evolve"`** — GA-determined breed (Boolean, per the paper), kept as the operator required |
| Movement | **per-agent LLM** — every living agent's move is an LLM decision, fail-closed to its breed's deterministic rule (Cobb-Douglas for Optimizer, γ-CES for Basic) |
| Trade | **stays the breed rule** (`decisions="rule"`) — this is @security's HALT (d): LLM per-agent trade is coherent only for the Optimizer/MRS breed; the Basic/evolve breed values by γ-CES and never consults the MRS markup, so an LLM trade seam there is incoherent |
| LLM parameters | **heritable genome** (`augment/llm_params.py`): `temperature, top_p, frequency_penalty, presence_penalty` — the `egress_safe` allowlist. `draw_genome` at gen-0 (provider defaults, no rng → parity), `mutate_genome` at each birth, `to_call_kwargs` applied at the agent's mediated movement call |
| Selection | **market-exit** — agents whose parameters make them unreliable strand and starve; reliable genomes reproduce and spread → the population **converges toward the best workflow-following parameters** |

Only **one** POLA gate was relaxed (exchange + `llm_agents` movement, `decisions="rule"`, non-policy).
Trade, reproduction, and breed gates are untouched.

## The sampling channel (how a per-agent evolved recipe reaches the provider)

An optional per-agent `sampling` recipe rides the agent's **own** `ModelAccess` handle →
`CapabilityManager._ask` → `backend.answer(prompt, sampling=...)`. It is forwarded **only after** the
revocation → budget → caveat checks pass (verify-before-trust), as a **fresh per-call copy**. `sampling`
falsy ⇒ `answer(prompt)` is called byte-identically (parity firewall). The recipe is produced solely by
`to_call_kwargs`, which strips everything outside the `egress_safe` allowlist — so no forbidden field
(`stop`, `system`, `seed`, `logit_bias`, …) can ever reach the provider through this path.

## @security ruling (delta S-1 / S-2)

**COND-PASS on both.** Conditions, all now met in code + tests:
- S-1(a) forward `sampling` only at `_ask` step 4 — ✔ `augment/manager.py`.
- S-1(b) fresh per-call copy — ✔ `answer(prompt, sampling=dict(sampling))`; test `test_sampling_is_a_fresh_per_call_copy`.
- S-1(c) parity when `None` + no forbidden field reaches `answer` — ✔ tests `test_sampling_kwarg_only_passed_when_truthy_else_parity`, `test_no_forbidden_field_can_reach_the_backend`.
- S-2(a) mint via `manager.grant` — ✔ `_mint_movement_cap`; (b) revoke on `_reap` — ✔; (c) run-level bound — the in-loop backend enforces per-run `maxcalls` + a global `$` cap **before** the backend; (d) dedicated `("llm_params", child_aid)` substream — ✔ test `test_determinism_dedicated_substream`.

**Live spend remains gated** on the run-level `maxcalls` + `$` ceiling being wired into the in-loop
harness backend (S-2 cond c) for the specific battery run — the stub validations below consume zero spend.

## Stub validation (zero spend) — 7/7

`experiments/battery` config-2 stub run + `tests/test_sugarscape_config2_llm.py` (7 tests) + 194-test
regression suite, all green.

| Check | Result |
|---|---|
| V1 movement fires per-agent | PASS (191 LLM decisions, 0 spurious fallback) |
| V2 evolved sampling reaches the backend | PASS (recipe on every live call; gen-0 = provider defaults) |
| V3 genome inherits + **mutates** at reproduction | PASS (distinct temps across 455 births) |
| V4 revocation on reap + call accounting | PASS (reaped ids revoked; billed calls == backend calls) |
| V5 determinism (dedicated substream) | PASS (identical seeds → identical trajectory) |
| V6 parity firewall (LLM off ⇒ 0 backend calls; kwarg only when truthy) | PASS |
| **V7 convergence — GA evolves temperature → best/most-reliable** | **PASS: mean temperature 0.800 → 0.082 over 4,427 births** |

V7 is the operator's thesis, demonstrated: with a stub whose reliability falls as temperature rises,
market-exit selection drives the population's mean sampling temperature down toward the most reliable
value. (Convergence needs enough generations — gen-0 is uniform at the provider default by the parity
design, so the low-temperature genome must first arise by mutation, then be selected.)

## Cost re-estimate — DGA is no longer free

The correct integration makes **one LLM call per living agent per tick**, and the population **grows** via
reproduction, so calls/sim is now measured (not the old 3):

| Config | movement calls / simulation | avg living pop/tick |
|---|---|---|
| n=30, 120 ticks, split | **~5,400** | 45 |
| n=30, 200 ticks, split | **~14,900** | 75 |
| n=40, 160 ticks, split | **~14,300** | 89 |

This corrects doc 09's **"DGA ≈ $4 total / 3 calls per sim."** DGA now sits in the **expensive per-agent
tier** alongside Sugarscape (~1,883) and below ZI (~8,000) — order ~5k–15k calls/sim. Indicative $/sim:
~$0.009 (mistral, $1.6e-6/call) to ~$3.8 (sonnet, $7e-4/call) at the 5,400-call point. A rigorous
50-sim × 24-substrate DGA cross is therefore ~**$10–$500** on cheap models and into the low thousands on
frontier models — to be folded into the doc-09 projection before any paid battery.

## Files touched
- `augment/manager.py` — sampling channel on `ModelAccess`/`grant`/`_ask`; `ModelBackend.answer` protocol.
- `augment/llm_params.py` — 5 OpenRouter model registry keys (shared `_OPENROUTER_CONTINUOUS` set).
- `models/sugarscape_agents.py` — genome slots/defaults; `_llm_or_rule_choice`; base + Basic `_choose` route through it.
- `models/sugarscape.py` — gate-3 relax (Config-2 only); `_mint_movement_cap`; gen-0 + born-child grants; `_reap` revocation; movement telemetry widened; `llm_provider`/`llm_model` kwargs.
- `tests/test_sugarscape_config2_llm.py` (new, 7 tests); `tests/test_sugarscape_exchange.py` (gate-3 contract updated).

## In-loop harness (done)
`experiments/battery/run_inloop.py` `sim_dga` is rewritten to the Config-2 arm (`llm_agents=True`,
`breeds="evolve"`, `landscape="split"`, `decisions="rule"`, `llm_provider`/`llm_model` from the backend
slug); `OpenRouterBackend.answer` applies the agent's evolved sampling recipe (re-filtered to the
authoritative `SAMPLING_ONLY_FIELDS` allowlist), and the backend already enforces the run-level `maxcalls`
+ global `$` ceiling before every call (@security S-2 cond c). Validated end-to-end with the stub at zero
spend.

## Not yet done (before a paid battery)
1. Fold the corrected DGA calls/sim (~5.4k–15k) into the doc-09 projection numbers (doc 09 is annotated as superseded; the full-cross total has not been recomputed).
2. Governance close-out: @code-hygiene (Rule 2) ✔, @conflict-auditor (Rule 8) ✔, daily summary (Rule 10) — pending this session's closeout.
3. Choose the paid-battery scope (models × ticks × seeds) and the run-level `maxcalls`/`$` cap for the DGA arm, given it is now an expensive per-agent seam.
