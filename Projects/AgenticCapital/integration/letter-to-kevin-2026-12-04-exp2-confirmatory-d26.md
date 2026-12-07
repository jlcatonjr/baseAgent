# Letter to Kevin — Experiment 2 Confirmatory Launch Approval (D26)

**Date:** 2026-12-07  
**From:** Jim  
**To:** Kevin  
**Subject:** Experiment 2 confirmatory battery — ready for your D26 sign-off

Hi Kevin,

Experiment 2 is ready for the confirmatory battery launch once we have your D26 sign-off. Below is the exact frozen configuration and pre-launch checklist for your review.

## 1. Frozen design & registration
- **Registration:** `Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md` (final, EP6b, 2026-12-01; `draft: false`, `pending_decisions: []`).
- **Config file:** `Projects/AgenticCapital/experiment2/config/experiment2_v0.json`
  - **Shape:** 175 blocks × 12 script-card LLM cells = 2,100 LLM runs (plus 9 rule-based control arms), `5 periods/run`, `20 quote turns/period` (100 calls/trader max) × 30 traders (15 buyers + 15 sellers) → ≤ 3,000 calls/run.
  - **Design shape hash (`shape_sha256`):** `f1f75176cbd0c81946b5a7aa820f97cb48513b3643ac7204045d068bbd2fea05`
  - **Confirmatory release tag:** `v1.3.0` (`30f7c651b27a16f419ddab7f35e4378e0b95b754`; wheel `baseagent-1.3.0-py3-none-any.whl`, SHA-256 `13a9a71b639dd947ab36e28cef1ad6ffa22e3d95c7d3b759e5e813d98a42b89d`)
  - **Confirmatory `plan_sha256` (at `v1.3.0`):** `504a97a227219a745d6818420de172ec1f2449a4fa891d573d0d28ad7a20bd60` (computed on `chore/exp2-harness-v1.3.0` `ae099122`, which populates the `v1.3.0` `harness` block above; D26 approval is contingent on `chore/exp2-harness-v1.3.0` merging unchanged to `origin/main`—any diff invalidates `plan_sha256`; earlier draft hashes were `222940c6…` at `#584` and `736ac19b165a4bacd67911499bed02db8ed7f62e6847abb79b024b9e08775b74` on `dev/main` `b8bbee65`).
- **Frozen model & provider pin:** `openai/gpt-6-luna` via OpenRouter pinned to `openai` (`served_provider: "OpenAI"`, fallbacks off; X18).
- **Cells & control arms:**
  - **Primary family (`none`, cap `$1.10`/run):** `LC-0`, `LU-0`, `LC-R`, `LU-R` (`ZI-C` / `ZI-U` × no-rules / `market_rules`)
  - **Diagnostic family (`none`, cap `$1.10`/run):** `LC-N`, `LU-N` (neutral seam, X7), `LC-V`, `LU-V` (reversed seam, X8)
  - **Secondary family (`medium`, cap `$7.50`/run):** `LC-0-M`, `LU-0-M`, `LC-R-M`, `LU-R-M` (X16/X23)
  - **Rule-based control arms (9):** `ZI-C`, `ZI-U`, `ZI-C-desc`, `ZI-U-desc`, `TAKE`, `ZIP`, `ZIP-posted`, `ZIP-tuned`, `GD`
  - **X9 card-screen (`experiments/exp2/card_screen.py`, 240 calls, worst case `$0.2091`, cap `$0.50`):** Completed 2026-12-06 on `origin/main` `d806c8a1` (`plan_sha256` `0d872c5f…`): 240/240 replies, `$0.0414` settled cost (vs `$0.2091` worst-case / `$0.50` cap), 0 reasoning-off breaches across all 160 `none` calls (157/160 usable, 98.1%; 69/80 `medium` usable, 86.25%; 24 transient `BackendError` retries); report-only, no blocking finding.

## 2. Cost & operational safeguards
- **Planning estimate (from 2026-11-30 planning pilot):** `$2.38/block` settled → `~$417` across 175 blocks.
- **Worst-case dry-run bound:** `$5,727.22`; plan reservation cap total: `$6,790.00`.
- **Execution guardrails:**
  - Launched via `scripts/operator/run-exp2-confirmatory.sh` (EP10) with `EXP2_FRAMEWORK=installed` on the verified `v1.3.0` wheel (Python `3.12.7`): enforces mains power (`pmset -g batt` → `AC Power`), held sleep assertion (`caffeinate -i -s`), one-runner guard, dry-run gate, and operator confirmation.
  - Cryptographic release identity gate (`identity.require_confirmatory_exp2`) verifies the installed `v1.3.0` wheel (`direct_url.json` + `RECORD`), Python `3.12.7`, and `Projects/AgenticCapital/experiment2/plan/EXP2-APPROVED.json` committed on `origin/main` with `@security` `PASS` clearance before reading `.env`.
  - Clean-boundary pause/resume via `scripts/operator/exp2-pause.sh`.

## 3. What I need from you (D26)
Please reply confirming that you:
1. Approve launching the Experiment 2 confirmatory battery (`blocks 1-175`) on `v1.3.0` under the frozen plan and `v1.3.0` `plan_sha256` above;
2. Ratify relayed rulings **D5-19–D5-21** (`Projects/AgenticCapital/integration/remaining-items-2026-11-16/decisions.csv`) and the **six §12 departures** (`Projects/AgenticCapital/experiment2/registration/REGISTRATION_SPEC_DRAFT.md` §12, including departure 4 per **D5-22**); and
3. Confirm the candidate §12 departure for the **X9 card-screen order** (the planning pilot ran before X9).

Once you confirm, I will record D26 and `@security` `PASS` clearance in `Projects/AgenticCapital/experiment2/plan/EXP2-APPROVED.json` on `origin/main` and start the run.

Best,  
Jim
