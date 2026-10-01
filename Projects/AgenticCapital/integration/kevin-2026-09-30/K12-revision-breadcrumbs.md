# K12 convergence: breadcrumbs for Kevin's revisions

- **Date:** 2026-10-01 · **Branch:** `ac-k12-converge` (from `main` at `36fa115`; not merged, not pushed).
- **Why this file exists:** K12 steps 2 to 5 (`K12-convergence-and-tag.plan.md`) converge the production layer onto
  `main`'s harness. Every commit that touches Kevin's files is its own commit, labelled "(science-side, within approved
  K-a)" or "(FOR KEVIN'S APPROVAL)", so each layer can be reverted or amended alone.
- **Interim pin (FOR KEVIN'S APPROVAL):** `b4ff86f`, the branch commit just before the re-pin commit `90520a1`. Its
  tree is `main` plus the K12 commits, so the pin is a real harness state. The pin is re-pinned to `harness-a12-v2` at
  K5.

## The layers

| Commit | What | Touches Kevin's files? |
|---|---|---|
| `ed344ea` | (g) The redaction test asserts the property on the redacted field (`generation_id` is `***`; the key appears nowhere). The backend now redacts the key itself, so the coordinator no longer marks `redacted`. | yes: `sim/test_pipeline.py` (one assertion; science-side test maintenance) |
| `5e962bc` | (a) The sealed backends sit behind the mediation layer. Each run's backend is bound to its seed, and each call has a context-local call identity (R15). | no |
| `26a9258` | (f) Settlement reads `meta['usage_invalid']`, and the tariff comes from `endpoint_tariff`. `ValidatedTransport` and `_usage_problem` are retired. | no |
| `cfc494a`, `c682e4d` | (c) `params_digest` and `context_digest` enter the execution identity and the approval; a run under another digest is refused. Adds a test. | test only: `sim/test_pipeline.py` (new test) |
| `f96a752`, `34e75b2` | (d) The drift reader uses `uniformity.check_receipt`/`expected_service`. Your unreported-provider rule is kept exactly (shown equal on every case). `service.py` is unchanged, so the analysis freeze stands. | test only |
| `8818911`, `d9482f7` | (e) The conformance gate (`check_manifest` under the policy pin, then the exact manifest entry) guards `_authorize` and the screen. | test only |
| `af616da`, `f56cab1` | (b) `assert_session` runs in the coordinator and in every worker, with the run seed. | test only |
| `2461fd6` | Threading: `Run` builds its market with its own schedule (`market_model`). The global `make_schedule` patch and `_BUILD_LOCK` are gone. | yes: `sim/ac_sim.py` |
| `81b1f4b`, `2b21798` | Threading: the redaction secrets are per coordinator. The process constraints are documented. A test shows `workers=4` equals `workers=1`. | test only |
| `4f91006`, `1241060`, `0c3261f` | The seam: `Run(decider=)` receives its decider (other parts are handed to `decider.make`). `screen.py` and `diagnostics.py` record through `PRODUCTION.call_record`. | yes: `sim/ac_sim.py`, `sim/screen.py`, `sim/diagnostics.py` (imports and the constructor) |
| `4a0718a`, `b4ff86f` | R25: the screen runs per (model, condition), and every condition a run uses needs its passed screen. The t0 extension test now first runs the t0 screen. | yes: `sim/test_pipeline.py` (one existing test gains the t0 screen and one assertion; two new tests) |
| `90520a1` | **FOR KEVIN'S APPROVAL:** re-pin to `b4ff86f` (config `harness.commit`/`tag`, the test literal, README) | yes: config, test literal, README |

## For Kevin's decision

1. **The interim re-pin** to `b4ff86f` (`90520a1`).
2. **The R25 threshold.** Each condition uses the existing cutoff (6 of 240). It is flagged in
   `run_screen_for_model` until your spec v2.9 rule arrives.
3. **Jev under the gate.** The manifest declares Jev outside itself. The gate admits Jev for the core condition only.
   The worker's session is checked against the digests of Jev's own sealed backend, not a manifest entry.
4. **The v11 configuration declares no sampling keys.** Under v11, no production profile can equal a manifest entry, so
   the gate refuses all production work until the v12 profile keys exist. The tests declare those keys for their
   duration only.
5. **Your pricing recipe refuses claude-haiku-4.5.** Its Bedrock snapshot's `input_cache_write` price is above its input
   price. This predates K12, and the bound is unchanged.
