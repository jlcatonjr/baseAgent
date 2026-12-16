# Experiment 3: confirmatory and comparison-wave runner

**Date:** 2026-12-16 (UTC). **Branch:** `feat/exp3-confirmatory-runner`, off `main`.

## Goal

A fail-closed, resume-safe runner for Experiment 3's confirmatory Luna wave and the comparison-model waves, under the
analysis plan locked on 15 December (sha256 `f5c0d889…`) and its Amendment 1 (sampling follows the uniformity manifest;
pending the PI's word). No live call is made by this work.

## What it does

- `experiments/exp3/run_wave.py`: gates every run on the plan lock, the cap approval, the seeds (`30..59` confirmatory,
  `90` pilot), each model's approved cap and ceiling, and, for live runs, G2 and the split deny test.
- Each model's profile is its manifest `core` entry with only `max_tokens` changed (1024); a model with no entry is
  refused (Haiku 5.5 today).
- One `ChatBackend` per run, bound to the run's seed; every call gets a stable per-call identity, so a retry keeps its
  seed.
- A dry run builds the real backend, keyless, with a transport that refuses every send: it checks the profile against
  the pinned endpoint snapshot and records the same digests a live run would. A scripted backend answers.
- Each record carries model, slug, provider pin, profile, digests, reported model and provider, plan sha256 and
  harness commit.

## Checks

- `tests/test_exp3_run_wave.py` (10 tests); the full Experiment 3 suite (145 passed, 152 skipped: the Wasm toolchain
  tests, skipped as on main).
- Dry runs on the real lock and approvals: Luna confirmatory, Gemma and Gemini pilots pass; Haiku 5.5 is refused.

## Not in scope

Any live wave (each needs the PI's cap approval); the Haiku 5.5 manifest entry (needs a policy re-pin and the
approvers' word); Experiment 4's harness (its own branch).
