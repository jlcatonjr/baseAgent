# Experiment 4 harness changes (pre-registration §2.7, PI rulings 1-8)

Branch `feat/exp4-harness`, off `main`. Implements the harness changes the locked Experiment 4 pre-registration
requires before the live pilot, and runs the zero-spend scripted pilot (§5). No live or paid call; no key read.

1. `CDAMarketModel` accepts `llm_agents` as a set/frozenset of trader ids (exactly those traders; no RNG draw).
2. The battery runs Experiment 2's symmetric world with Trader 0 (value 110) as the one LLM trader, ZI-C elsewhere,
   and the manifest's `core` profile for the model with only `max_tokens` changed (1024).
3. Per-run records (`runs.jsonl`, fsync'd), persistent gateway state and journal, resume without duplicates,
   a per-arm cap (one arm per live invocation; a cap below one reservation stops before any call), confirmatory and
   pilot seed gates, and gateway errors recorded as infrastructure events.
4. One orchestrator prompt for clone and team renders, with a test that diffs them.

5. Per-call seeds on the gateway path. The manifest profile's `seed_policy` could not be carried: the gateway bound no
   run seed or call identity, so the sealed backend would refuse every live call. Fixed with `Gateway.bind_run` and
   `Gateway.call_identity` (in process only; a socket client cannot reach them), and `TimeoutBackend` running each
   call in a copy of the caller's context. The battery binds the run seed per run and one identity per outer call of
   Trader 0, `(0, 0, n)`, as Experiment 3's runner does. @security: PASS. Its advisory (refuse a seed rebind in the
   multiturn and runner backends) is not taken: one gateway session serves every run of an arm and rebinds per run.
   Tests and two mutation checks (context copy removed; adapter identity removed) are caught.
