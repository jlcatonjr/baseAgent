# K5: One tag (`harness-a12-v2`) and one re-pin manifest

- **Parent:** `00-metaplan.md` · **Branch:** merge `ac-k-harness` → `main` (`ac-k4-runperiod`, if adopted, is merged
  into `ac-k-harness` first, by K4 step 6; K4 is deferred) · **Status:** REVISED v3, current through K6-decisions
  R20 (v2 followed the `@adversarial`, `@conflict-auditor`, `@technical-validator` and `@security` reviews,
  2026-09-30); not started
- **Source:** Kevin's letter L1 (their pinned set now includes `augment/backends/openrouter.py`, `reply.py`,
  `__init__.py` and the `snapshots/` folder; "a local edit to any of them fails the dirty check") and L8–L9
  ("ideally in the same commit, so that we re-pin only once").

## 1. Why one tag

Every K1–K3 change touches a file Kevin pins, and every new snapshot is a new file in a folder they pin. Each
re-pin changes Kevin's `CODE_ID` and forces them to re-freeze. So all harness changes from this round ship in
**one** commit, tagged once, with one manifest.

## 2. Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator | Gate check: K3 and K1 complete on `ac-k-harness`; K2 steps 1–9 done (snapshots, manifest rows, preflight, strings table); Jim's decisions recorded (K6 §3; §4–§5, R1–R20); K6-D1 decided (and K4 merged into `ac-k-harness` if adopted); K9 steps 3–4 landed, or a second re-freeze declared (K9 §2); the steps CSVs show `done` | checklist | K1–K4, K6 §4–§5, K9 |
| 2 | orchestrator | Regression: root `pytest` (no new failures beyond the 18 already on `main`); `a12_compat_check.py` against Kevin's real client; K1's parity and manifest checks; K1's drift check against live endpoints (the blocking fields must pass; advisory drift is reported to Jim before tagging) | pass record | 1 |
| 3 | `@security` | Review the full diff `harness-a12-v1..HEAD`. Run `agentteams.scan` over every changed pinned file, snapshot and evidence file, and confirm `.env` is neither staged nor tracked | log row | 2 |
| 4 | `@code-hygiene`, `@adversarial`, `@conflict-auditor` | Merge-ready review of the branch and of this manifest | findings | 2 |
| 5 | git-operations | Merge `--no-ff` to `main`, tag `harness-a12-v2` (annotated), push branch and tag without force, **only after Jim's recorded approval** | tag | 3, 4, Jim |
| 6 | primary-producer | `../harness-a12-v2-repin.md`: the tag and full commit hash; the sha256 of every file in Kevin's pinned set (their original nine, plus `openrouter.py`, `reply.py`, `__init__.py` and every file in `snapshots/`), with the change since `harness-a12-v1` marked; what changed and why (K1, K3, K4); the K2 strings table; `params_digest` and `context_digest` for each manifest variant; the sha256 of Kevin's `sim/ac_sim.py` as the reference driver (K4); a note that `experiments/harness/llm_uniformity.json` is outside Kevin's pinned set, with an offer to pin it; the re-pin procedure (the same as for v1) | manifest | 5 |
| 7 | `@technical-validator` | Recompute every sha256 in the manifest from the tag and check it | findings | 6 |

## 3. Acceptance

- One tag. Every file Kevin pins has a sha256 in the manifest that matches the tag.
- The files this round does not change (Kevin's original nine, unless K4 is adopted) are listed as unchanged.
- The manifest says plainly what Kevin must do (re-pin) and what is optional (`params_digest`, `assert_session`,
  `check_receipt`, the drift check). It lists, as **changes Kevin must accept** (K6-D9), every behaviour that
  differs from `harness-a12-v1` on invalid input: `usage_invalid`; `reply_invalid`, with an empty Jev reply for a
  choice outside the criteria; and a NaN or negative cost, which is no longer stored. It also lists what changes
  on **every** reply, following Jim's selections: `params_digest` and `context_digest` in `meta` (K6-D3b); the
  new profile keys and the explicit sampling values, including the derived `seed` (K6-D3c, R15: from the call
  identity, with `seed` and `call_identity` in `meta`); the strict standard with one common `max_tokens`,
  `provider_fixed` conformance and the R11 known-value rule (R1, superseding K6-D3a's split); the policy
  exceptions (R12, R17, R18, R20); and the provisional roster (R13, R14, R17, R19). All of these are
  provisional: Jim decided them, and Kevin approves or edits them through the K8a memo.

## 4. Risks

- A snapshot refreshed after tagging means another re-pin. The drift check in step 2 runs as late as possible,
  just before tagging. Only blocking-field drift halts a screen after the tag; it goes to Jim and Kevin and never
  causes an automatic re-tag.
- Pushing a tag is outward-facing: step 5 waits for Jim.
