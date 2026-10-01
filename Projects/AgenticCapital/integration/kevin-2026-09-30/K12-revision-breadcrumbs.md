# K12 convergence: breadcrumbs for Kevin's revisions

- **Date:** 2026-10-01 · **Branch:** `ac-k12-converge` (from `main` at `36fa115`; not merged, not pushed).
- **Why this file exists:** K12 steps 2 to 5 (`K12-convergence-and-tag.plan.md`) converge the production layer onto
  `main`'s harness. Every commit that touches Kevin's files is its own commit, labelled "(science-side, within approved
  K-a)" or "(FOR KEVIN'S APPROVAL)", so each layer can be reverted or amended alone.
- **Interim pin (FOR KEVIN'S APPROVAL):** the commit immediately before this branch's LAST commit, which is the re-pin
  commit and names the pin's SHA in its message and in the config. That tree is `main` plus the K12 commits and both
  rounds of merge-review fixes, so the pin is a real harness state. It supersedes `b4ff86f` (re-pin `90520a1`) and
  `aa388d3` (re-pin `1425182`). The pin is re-pinned to `harness-a12-v2` at K5.

## The layers

| Commit | What | Touches Kevin's files? |
|---|---|---|
| `ed344ea` | (g) The redaction test asserts the property on the redacted field (`generation_id` is `***`; the key appears nowhere). The backend now redacts the key itself, so the coordinator no longer marks `redacted`. | yes: `sim/test_pipeline.py` (one assertion; science-side test maintenance) |
| `5e962bc` | (a) The sealed backends sit behind the mediation layer. Each run's backend is bound to its seed, and each call has a context-local call identity (R15). | no |
| `26a9258` | (f) Settlement reads `meta['usage_invalid']`, and the tariff comes from `endpoint_tariff`. `ValidatedTransport` and `_usage_problem` are retired. | no |
| `cfc494a`, `c682e4d` | (c) `params_digest` and `context_digest` enter the execution identity. The approval records only `params_digest`; `context_digest` is bound only through the approval's `execution_sha` (the hash of the whole execution identity). A run under another `params_digest` is refused. Adds a test. | test only: `sim/test_pipeline.py` (new test) |
| `f96a752`, `34e75b2` | (d) The drift reader uses `uniformity.check_receipt`/`expected_service`. Your unreported-provider rule is kept exactly (shown equal on every case). `service.py` is unchanged, so the analysis freeze stands. | test only |
| `8818911`, `d9482f7` | (e) The conformance gate (`check_manifest` under the policy pin, then the exact manifest entry) guards `_authorize` and the screen. | test only |
| `af616da`, `f56cab1` | (b) `assert_session` runs in the coordinator and in every worker, with the run seed. | test only |
| `2461fd6` | Threading: `Run` builds its market with its own schedule (`market_model`). The global `make_schedule` patch and `_BUILD_LOCK` are gone. | yes: `sim/ac_sim.py` |
| `81b1f4b`, `2b21798` | Threading: the redaction secrets are per coordinator. The process constraints are documented. A test shows `workers=4` equals `workers=1`. | test only |
| `4f91006`, `1241060`, `0c3261f` | The seam: `Run(decider=)` receives its decider (other parts are handed to `decider.make`). `screen.py` and `diagnostics.py` record through `PRODUCTION.call_record`. | yes: `sim/ac_sim.py`, `sim/screen.py`, `sim/diagnostics.py` (imports and the constructor) |
| `4a0718a`, `b4ff86f` | R25: the screen runs per (model, condition), and every condition a run uses needs its passed screen. The t0 extension test now first runs the t0 screen. | yes: `sim/test_pipeline.py` (one existing test gains the t0 screen and one assertion; two new tests) |
| `90520a1` | First K12 re-pin to `b4ff86f` (superseded by `1425182`) | yes: config, test literal, README |
| `2860559` | The uniformity manifest's `coverage.declared_outside` lists Jev as structured data (slug, backend, conditions). The policy pin is unchanged, and `check_manifest` passes under it. | no (harness manifest) |
| `a9ce5c3` | The gate reads Jev's exclusion from that flag, not from prose. | no |
| `dd3b121` | **Merge review, blocking.** Production work runs only under a session the gate admitted on that coordinator. `run_cell`, `run_interleaved` and `Coordinator.run` with a production client are refused before any call. A recorded production run is adopted, published or continued only if every successful receipt carries the admitted `params_digest`. Hygiene. | no |
| `5e3e034` | **Review round 2.** F1: a production factory or client is never run as a fixture. That covers `fixture=True`, `offline_factory`, `offline_factories`, `offline_client`, and a fixture factory whose clients use the real transport. Each is refused before any call. F5: the R28 guard watches only cache writes and web search; cache reads never halt. F4: a missing provider cost is flagged for R28 models (no halt). | no |
| `d26e893` | Round-2 tests (F1 at every entry point, F4); the R28 test adjusted; the K12 tests restore `OPENROUTER_API_KEY`. | yes: `sim/test_pipeline.py` (K12 section only) |
| `dbff193` | **R28, FOR KEVIN'S APPROVAL** (see below). | no |
| `aa388d3` | Review tests (14 K12 tests in all). One existing test now makes its production journal under an admitted session; its assertions are unchanged. `ac_sim` docstring. | yes: `sim/test_pipeline.py`, `sim/ac_sim.py` (docstring) |
| `1425182` | Re-pin to `aa388d3` (superseded by the branch's last commit) | yes: config, test literal, README |
| last commit | **FOR KEVIN'S APPROVAL:** re-pin to the commit before it (config `harness.commit`/`tag`, the test literal, README) | yes: config, test literal, README |

## For Kevin's decision

1. **The interim re-pin** (the branch's last commit).
2. **The R25 threshold.** Each condition uses the existing cutoff (6 of 240). It is flagged in
   `run_screen_for_model` until your spec v2.9 rule arrives.
3. **Jev under the gate is weaker than a manifest model.** Its admission depends on the manifest's coverage declaration
   (`coverage.declared_outside`) agreeing with the production layer's own list; there is no manifest entry. Its
   session spec is the digests of its own sealed backend, so the worker assertion only shows each worker matches the
   backend built at the gate. Its real anchor is the execution identity recorded at its screen (and the approval's
   `execution_sha` and `params_digest`). Core condition only.
4. **The v11 configuration declares no sampling keys.** Under v11, no production profile can equal a manifest entry, so
   the gate refuses all production work until the v12 profile keys exist. The tests declare those keys for their
   duration only.
5. **R28, a production-layer change to your spending rule (Jim, 2026-10-01).** Your recipe refused claude-haiku-4.5
   on Bedrock: `input_cache_write` 1.25/M is above the 1.00/M prompt price, `input_cache_write_1h` was an unknown
   component, and `web_search` (0.01) was not zero.
   - The recipe now treats cache-write, cache-write-1h and web-search components as unreachable when the sealed
     request cannot trigger them. This is read from the sealed backend's own settings and prompt shape. Cache markers,
     non-string content, tools, plugins, `web_search_options` or an `:online` slug would make them count again.
   - The reservation stays at the prompt price.
   - Settlement guard: a receipt reporting nonzero cache-WRITE or web-search usage halts the directory. Cache reads are
     allowed by the recipe and never halt (F5). A cost above its reservation halts as before.
   - **The R28 cost guard relies on OpenRouter reporting `usage.cost`** (F4). With no reported cost, the settlement
     source is `tokens`, which reprices the reported tokens at the prompt and completion prices only, so a
     cache-write surcharge is invisible; or it is `reservation`, which keeps the reservation. In neither case can a
     surcharge exceed the reservation visibly, so nothing halts.
   - `main`'s chat backend does not copy cache fields into `meta`, so for chat the field guard rarely applies.
   - Mitigation (flag only, Kevin's ledger semantics unchanged): for a production model whose tariff has a component
     R28 classifies unreachable, a receipt settled without the provider's cost is marked `cost_unreported_r28`.
