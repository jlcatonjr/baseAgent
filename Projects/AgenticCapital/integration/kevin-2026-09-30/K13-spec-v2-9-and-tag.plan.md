# K13: Spec v2.9 / v0.8 approval, T=0 robustness in the harness, and the harness-a12-v2 tag

- **Parent:** `00-metaplan.md` · **Date:** 2026-10-01 · **Status:** DONE (2026-10-02)
- **Source:** Kevin's two letters of 1 October:
  - approvals of the K12 interim pin (`ac-k12-test-pin`, `4112786`) and of R28; the screen pass rule at both
    temperatures is ≤6/240;
  - spec Part A v2.9, Parts B–D v0.8 and a draft `experiment1_v12.json`, on branch
    `agentic-capital-experiment1-spec-v2-9` (`a4f33a9`), merged as sent (`639cc10`, `@security` PASS).
- **Reviews:** Main Analysis Expert (all costs recomputed: $904 / $1,427 / $2,489, allocations $2,300) and the
  orchestrator. Findings:
  - haiku's core profile lacks `temperature`, which v12's required keys demand, so `ac_sim` would refuse it;
  - `EXTENSION_CELLS` lacks LT-B-t0 and LL-B-t0;
  - three stale spec lines.

## Jim's decisions (2026-10-01)

| # | Decision |
|---|---|
| R29 | **Approve Parts A v2.9 and B–D v0.8,** and ask for three small edits: A0 says two models were removed, not three (qwen3-14b); C4's "for Kevin and Jim to fix" is stale; B1 item 3 says "the temperature-0 cell" (singular). |
| R30 | **Gap rule (a): accept, with three labels** proposed in place of two: "agrees at T=0" (both resolved, the same); "not contradicted at T=0" (T=0 unresolved); "temperature-dependent" (both resolved, different). This changes no claims and no error rates. |
| R31 | **Gap rule (b): accept, with three additions.** Report the T=0 screen's count, worded differently from C6/C7's "no cell". Run both screens before the plan freeze, so the T=0 reserve is fixed first. Money freed by a failed T=0 screen goes to unallocated funds, never to larger confirmatory cells. The reverse case (passes only at T=0) is excluded, as A8 says, and both screens are reported. |
| R32 | **Jev label: accept, with two additions.** The analysis checks that each returned choice is the argmax of the recorded probabilities. Jev's contrasts read "no T=0 variant", not the failed-screen wording. |
| R33 | **Allocations confirmed:** $2,300 in total (haiku $1,550), reserve $3,334, $4,366 unallocated, re-allocated after each pilot. Kevin is asked to state the 5% retry allowance beside the protocol ceiling (about $2,610 with it). |
| R34 | **Harness:** the mandatory T=0 cells get a **separate robustness entry point**. It has its own "robustness" phase and runs a model's LS-B-t0, LT-B-t0 and LL-B-t0 only if its T=0 screen passed. The T=0 costs are reserved in the plan, and a completeness check confirms every T=0 cell finished. Optional extensions stay separate, and a failed T=0 screen does not block them. |

## Steps

| Step | Agent | Action | Outputs | Depends on |
|---|---|---|---|---|
| 1 | orchestrator | Record R29–R34; this plan; draft reply to Kevin (approval, three edits, R30–R33) | plan, `message-to-kevin-2026-10-01-v2-9.md` | — |
| 2 | primary-producer (isolated worktree, branch `ac-k13-robustness`) | R34: the robustness entry point and phase; T=0 screen precondition per cell; plan reserve for the T=0 cells; a completeness check; extensions decoupled from the T=0 screen. Plus the haiku core manifest profile gets an explicit `temperature: null` (request unchanged), so v12's required-key check passes. Tests run against v12 in memory as well as v11. Kevin's tests stay green; any science-side edits are labelled | commits | 1 |
| 3 | `@security`, `@adversarial`, `@code-hygiene` | Merge reviews | findings | 2 |
| 4 | orchestrator | Merge with breadcrumbs and push | merge | 3 |
| 5 | orchestrator | K5: the re-pin manifest for `harness-a12-v2` (sha256 of every pinned file, snapshots including gemma, manifest, policy pin); a final drift check; with Jim's approval, tag and push | tag, `harness-a12-v2-repin.md` | 4 |
| 6 | Kevin | Re-pin: CONFIG_PATH → v12, `harness.commit` → the tag; rerun the controls; re-freeze the analysis | — | 5 |

## Jim's decisions on the tag (2026-10-01)

- **Tag timing:** `harness-a12-v2` is cut **after Kevin approves (or edits) the K13 items**: the 1.25 T=0 cost
  margin, `close_t0_screen`, the analysis change, and the interim pin `d458a43`. Any edit then lands before the tag,
  so Kevin re-pins once. Re-pin manifest draft: `../harness-a12-v2-repin.md`.
- **Drift-check scope:** it defaults to the roster; dropped models' snapshots stay as evidence (`--all` checks them).
  Done; the live check is clean: 7 snapshots, 0 blocking.

## Close-out (2026-10-02)

- **Kevin's approval:** the K13 items are approved without edits: the 1.25 margin, `close_t0_screen`, the analysis
  change and the interim pin. Part A v3.0, item 14, records the approval; A0 dates the interim pin's approval to
  1 October. Kevin's message of 2 October delivers that record. He sends spec v3.0 / v0.9 on
  `agentic-capital-experiment1-spec-v3-0` (`7ed5cf6`), which makes Jim's three corrections. The branch is merged as
  sent.
- **Step 5:** `harness-a12-v2` is cut. Before the tag:
  - the manifest was re-verified (35 of 35);
  - the live drift check was clean (7 snapshots, 0 blocking);
  - a harness contract test pinning the four names the analysis reads was added
    (`tests/test_agenticcapital_analysis_contract.py`).

  The follow-up is `tmp/by-week/2026-W40/ac-kevin-v3-0-response.plan.md`; the reply is `../message-to-kevin-2026-10-02.md`.
- **Step 6 (Kevin):** the re-pin to v12. Two optional notes on the analysis precede its freeze (the reply, and
  `../experiment1-state-report-2026-10-02.md` §6).
