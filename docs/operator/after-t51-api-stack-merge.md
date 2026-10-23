# Operator checklist: merging the API stack after T5-1 (#214 to #217)

For Jim, once Kevin's T5-1 simulations have finished. Until then, merge nothing in this stack: #215 and #216 change
the Python package (`baseagent/`), and merging means a re-pin that would interrupt the runs.

## 0. Before you start

- [ ] Kevin confirms T5-1 is finished (his own message, not a status inferred from files).
- [ ] The T5-1 session has committed or cleared its own rows in `references/security-decisions.log.csv`. The main
      checkout held 58 uncommitted T5-1 rows on 2026-10-23; they are that session's, not this stack's. A merge while
      they are uncommitted will conflict in that file.

## 1. Rebase and re-check

The stack was cleared at these heads (the @security row on `docs/site-expansion-2026-10-23`):

| PR | Branch | Head when cleared |
|---|---|---|
| #214 | `docs/api-site-2026-10-22` | `56cbbce2` |
| #215 | `fix/api-remediation-2026-10-22` | `7da089dc` |
| #216 | `fix/ports-reach-facets-2026-10-22` | `622f5a5b` |
| #217 | `docs/site-expansion-2026-10-23` | `1b07b04f` |

#217's head has since moved to `d789b604`, which adds only this checklist and the clearance row. The row is
append-only and binds to `1b07b04f`, so condition (2) applies: @security re-reviews whatever the final heads are.

- [ ] Rebase each branch onto the one below it, the bottom onto `main`. Resolve `workSummaries/daily/2026-10-23.md`
      and `CHANGELOG.md` conflicts by keeping both sides' entries.
- [ ] A rebase changes the heads, so ask @security to re-review the new heads before signing (the clearance is bound to
      the heads above).
- [ ] Retarget #215 to `main` after #214 merges, and so on, so that each PR gets CI. CI green on each at its final
      head: tests (including the new Julia step, which runs the Julia reach test in CI for the first time),
      conformance, the docs build and lean-gates where they run.
- [ ] Re-run `python -m agentteams.scan` over every file the final heads change; no new high findings (the known ones:
      the vendored SES, older security-log rows, the fixed wasi-sdk path in the C and C++ build scripts).

## 2. Sign the clearance

From a plain terminal, outside any agent session, with the key injected for this one command:

```bash
AGENTTEAMS_DECISION_SIGNING_KEY="$(security find-generic-password -s baseagent-decision-key -w)" \
  python scripts/append_signed_decision.py \
    --ledger references/security-decisions.log.csv \
    --requesting-agent security --verdict PASS \
    --action "Merge the API stack #214-#217 at heads <the re-reviewed heads>" \
    --conditions "T5-1 recorded complete; heads as re-reviewed by @security; CI green on each PR; scan re-run clean; merge in order 214-217; no backport to release/0.2; Kevin's 0.2.7 wheel untouched; row-380 (3a)-(3d) before the first Pages deploy"
```

The script refuses to run without the key and never prints it (`scripts/append_signed_decision.py`).

## 3. Merge, in order

- [ ] #214, then #215, then #216, then #217, each with CI green after the one below has merged. No backport to
      `release/0.2`: Kevin's 0.2.7 wheel is installed by hash and does not change.

## 4. After the merge

- [ ] `node wasm/scripts/check-artifacts-fresh.mjs` in the main checkout. Rebuild what it lists, in the order it gives:
      the in-guest builds and `wasm/probes/inguest/build-probes.sh` before `build-inguest-wasmtime.sh`. Run it again
      until every record is FRESH and only `endojs-probe` (built by hand) is UNTRACKED. Artifacts built before 2026-10-23 by six scripts show as UNTRACKED until
      rebuilt (`wasm/scripts/README.md`).
- [ ] Re-pin Kevin's environment to the merged release, and tell him what changed for his runs: nothing in Experiment 1's
      pinned 0.2.7 wheel changes; the 1.1 changes are in `CHANGELOG.md`.
- [ ] Before the repository goes public: meet row 380's conditions (3a)-(3d) for the first Pages deploy (it runs
      automatically on the first push to `main` once the repository is public); set Pages source "GitHub Actions"
      (Settings -> Pages); then run `node tests/e2e/api_site_e2e.mjs --public` on the built site.
