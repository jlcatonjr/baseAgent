# Metaplan: response to Kevin's round-7 letter (2026-09-30)

- **Date:** 2026-09-30 · **Owner:** baseAgent orchestrator for James Caton (harness) · **Status:** REVISED v5
  (current state in §10). v2 followed the `@adversarial`, `@conflict-auditor`, `@technical-validator` and
  `@security` plan reviews (2026-09-30; revision log in §9). **Jim's decisions recorded 2026-09-30**
  (`K6-decisions-2026-09-30.md` §3, §4 R1–R10 and §5 R11–R20, all provisional; Kevin approves or edits them
  afterwards through the K8a memo). Plan consequences in K1 §8, K2 §9, `K2-conformance-table.md` rev 3, K5 §3,
  K9. K3 code `88122d3`; K1 code `af775ca`, `b15280b`; K2 snapshots `171b144`, roster rows and preflight script
  `86e073d`, live preflight evidence `fbb6513`, haiku t0 row and K8a memo revision `7db14cb`. v11 (merged at
  `7a22221`) and all the K1–K9 work were pushed to `origin/main` at `402f426`, and the K8a memo and message were
  sent. Since then (plan **K10**): Kevin's reproduction inputs merged (`679203d`), regression tests `363bb38`,
  code-hygiene refactor `1992027`, the haiku t0 live check (`53549ad`, evidence `2df4b73`) and the temperature
  evaluation. Post-merge code-review fixes are in progress (§10).
- **Written for:** James Caton (who decides), Kevin Vallier (simulation; GitHub `selfreferencing`; they/them),
  John Schuler (drafting), and the agents that will carry out the plans.
- **Source:** Kevin's letter of 2026-09-30, written by Kevin's Claude at Kevin's request. It reports red-team
  rounds 6–7, answers the decisions packet (`../P0-decisions-packet.md`), and asks Jim for two things before any
  model's screen.
- **Predecessor:** `../00-metaplan.md` (P0–P6, complete 2026-09-29). Tag `harness-a12-v1` → `06fdbc7`.

## 1. What Kevin's letter asks of us, item by item

| # | Letter item | Kind | Plan |
|---|---|---|---|
| L1 | Re-pinned to `harness-a12-v1`. `augment/backends/{openrouter,reply,__init__}.py` and `snapshots/` added to the pinned files. 44,000 control runs identical | Information. It sets the scope of the next re-pin | K5 |
| L2 | Unreported provider: the receipt is counted but not used; the run halts only on a *reported*, different provider or model. Jev must always report both. Every reported value must match the snapshot's `provider_name` and the model slug (exactly, or with a dated suffix) | Kevin's decision, departing from our recommendation. Kevin and Jim decide whether to accept it | K6-D2; K1 X8 (a source-side checker Kevin can call) |
| L3 | Cost labels per receipt; estimated and reported dollars kept apart | done by Kevin; acknowledge | K6 |
| L4 | `run_controls.py` bug fixed | done by Kevin; acknowledge | K6 |
| L5 | `models/cda` attribution to `84042e9` confirmed | done; record | K6 |
| L6 | Jev instruction sentence proposed | decision for Jim and Kevin | K6-D6 |
| L7 | Four findings to close at the source: `endpoint_prices`, invalid usage dropped silently, Jev probability keys unchecked, a shallow profile copy | harness fixes | K3 |
| L8 | **Before any screen:** snapshots for `mistral-nemo`, `qwen-2.5-7b`, `gpt-5-nano` and the frontier model (probably `claude-haiku-4.5`, reasoning off), plus the provider and model strings each API reports | harness deliverable plus a capped live preflight. Kevin's list as sent; the provisional roster now differs (R13, R14, R17, R19; K2 §2) | K2 |
| L9 | **Before any screen:** Jim's decision on A12 item 7 (`run_period`), ideally in the same commit. Deferring it is acceptable | Jim's decision, then optional implementation | K6-D1, K4 |
| L10 | Kevin sends the updated experiment folder after round 8 | intake. Round 8 is on hold (Kevin's second letter). Kevin pushed v11 (`251b39c`); it is merged as-is into `main` (`7a22221`) and pushed (`402f426`) | K9 step 1, done (K7 superseded) |
| L11 | Hayek: Kevin will find out what Smith's complete-information subjects saw | nothing for us; registry rows stay `build` | K6 (record) |

**Operator directive (Jim, 2026-09-30):** build mechanisms that keep **LLM parameters uniform across
execution**. Every call, run, worker process and covered code path sends exactly the frozen, reviewed
parameters. Under Jim's strict standard (R1), every model is held to one full parameter set. A value the
provider fixes is recorded with its source and must equal the standard; a value that cannot be determined fails
(R11). Otherwise the model is substituted, unless a Jim-approved policy exception covers it (R12, R17, R18, R20).
**This is K1.** It works through these mechanisms:
- a deep freeze;
- a two-digest seal checked before every call;
- a manifest of variants, keyed by (model, condition: `core` or `t0`), with `provider_fixed` values,
  `policy_exceptions`, conformance checks and path coverage;
- a session assertion for each worker;
- strict-mode Python↔Node parity;
- a drift check with blocking and advisory fields.

## 2. The plans

| Plan | Scope | Main outputs | Waits for |
|---|---|---|---|
| **K1** LLM parameter uniformity | The mechanisms above; the expected-service checker; README ceiling | `openrouter.py`, `augment/backends/uniformity.py` (re-exports the checker), `augment/backends/uniformity_manifest.py` (the manifest checker, since `1992027`), `experiments/harness/llm_uniformity.json` (incl. the `allowed_exceptions` policy block), `check_snapshot_drift.py`, Node `strictProfile` (opt-in), tests | Code done (`af775ca`, `b15280b`; standard per R1, R2, R11, R15); hygiene refactor `1992027`. Open: `@security` code review (step 8), README (step 9), merge-ready audits (steps 10–11); the independent sha256 pin of the policy (post-merge review B2) in progress |
| **K2** Snapshots and conformance exploration | Snapshots; pin criteria; the conformance table and substitution proposals; a capped preflight on the roster (which also measured missing reports on cache hits); the strings table | snapshots, `K2-conformance-table.md` (rev 3), `k2_preflight.py`, evidence (`.json.gz` + strings table) | Steps 1–10 done (`171b144`, `86e073d`, `fbb6513`, `7db14cb`; step 10, the haiku t0 check, `53549ad` + `2df4b73`) |
| **K3** Backend source fixes | F1–F4; an invalid Jev reply becomes an empty reply plus `meta.reply_invalid` (R8) | `openrouter.py`, `tests/test_openrouter_k3.py` | Code done (`88122d3`); merge-ready audits as for the branch (header) |
| **K4** A12 item 7 | Decision memo; deferred (J1) | decision | K6-D1 (decided: defer); parked |
| **K5** One tag and re-pin | `harness-a12-v2` bundling K1–K3 (+K4 if adopted); regression; security scan; manifest, including the changes Kevin must accept | tag, `../harness-a12-v2-repin.md` | K1–K4, Jim's recorded decisions (R1–R20), K9 steps 3–4 sequencing, Jim's approval to push |
| **K6** Decisions | P0 addendum (§F: Kevin's five answers to open packet rows, plus three already-decided items, eight rows in all); decisions K6-D1 to D9 and R1–R20, all provisional. The query to Kevin before the tag is withdrawn | P0 addendum, `K6-decisions-2026-09-30.md` | Jim (recorded); Kevin's approval or edit via K8a |
| **K7** Round-8 folder intake | **Superseded by K9 step 1** (R7). Its security terms carried over to that intake | — | — |
| **K8a** Early memo | A short memo for Jim to send: v11 received and merged; the production/science seam (K-a to K-e); every provisional decision (R1–R20) for approval or edit; the round-6/7 reproduction inputs; whether the echoed key was real | `../memo-to-kevin-2026-09-30-early.md` (drafted `fec381c`, revised `7db14cb`) | Done: sent by Jim with `../message-to-kevin-2026-09-30.md`; pushed (`402f426`, R10). Follow-up draft: `../message-to-kevin-2026-09-30-followup.md` |
| **K10** Kevin's reply and remaining work | Intake of Kevin's reproduction inputs; regression tests; temperature evaluation; hygiene follow-ups; the haiku t0 check; P0 addendum; post-merge reviews | `K10-kevin-reply-and-remaining-work.plan.md`, `K10-temperature-evaluation.md` | Steps 1–6 done; step 7 in progress; step 8 pending |
| **K8** Reply and close-out | Reply memo (Jim sends it), STATUS, summary, final `@conflict-auditor` | memo, summary | K5, K6 |
| **K9** Production-layer takeover | Take over Experiment 1's production layer, then converge it with the harness (R7) | `K9-production-science-seam.md`, production package, convergence commits | Steps 1–2 done; step 3 waits on Kevin's approval of K-a to K-e; then K1, K3, K5 sequencing |

**Decisions (defined in K6):** Jim decides every one. All are provisional, and Kevin approves or edits them
afterwards through the K8a and K8 memos.
- K6-D1 (item 7), K6-D5 (spend cap), K6-D2 (unreported provider), K6-D3a/b/c (the standard, digests in `meta`,
  explicit values), K6-D4 (provider pins), K6-D6 (Jev sentence), K6-D7 (frontier model), K6-D8 (`reasoning`
  profile key), K6-D9 (invalid Jev reply).
- Round 3: R1–R10 (`K6-decisions-2026-09-30.md` §4) and round 4: R11–R20 (§5), which govern where they differ
  from the above; a later R governs an earlier one it supersedes (e.g. R15 over R9, R13 over R5, R17 over R6).

## 3. Dependencies and order

```
K6 (Jim decides, provisionally: §3, §4 R1–R10, §5 R11–R20) ──► K8a memo (Jim sends; push with it, R10) ──► Kevin approves or edits
K3 (code done) ──► K1 (code done) ──► K2 steps 4–9 (roster rows, preflight, strings: done) ──► haiku t0 check (R20; done, K10 step 5)
K10: repro merge + regression tests + refactor + t0 check + temperature evaluation (done) ──► post-merge review fixes (in progress) ──► push
Kevin pushed v11 ──► K9 step 1 (intake, done) ──► K9 step 2 (seam, done) ──► Kevin approves K-a..K-e ──► K9 steps 3–4 (move, converge)
K1 + K2 + K3 + K9 steps 3–4 + merge-ready audits ──► K5 tag harness-a12-v2 (push after Jim approves) ──► K8 reply
```

The lanes:
- **Done:** K3 code; K1 code; K2 steps 1–10 (including the haiku t0 live check); K9 steps 1–2; the K8a memo
  sent and pushed; K10 steps 1–6 (repro merge `679203d`, regression tests `363bb38`, the `@code-hygiene`
  follow-ups closed by `1992027`, the t0 check, the temperature evaluation, the P0 addendum).
- **Now:** post-merge code-review fixes (B1 `curl -q`, B2 the independent policy pin, N1–N6), in progress; then
  the `@adversarial` and `@conflict-auditor` post-merge reviews (K10 step 7) and the push (K10 step 8). Jim sends
  the follow-up message to Kevin.
- **Then:** K9 step 3, after Kevin approves K-a to K-e; K9 step 4.
- **Last:** K5. Kevin re-freezes once only if K9 step 4 lands before the K5 tag; otherwise a second re-freeze is
  declared (K9 §2).

## 4. Shared-file map

| File or area | Owner | Rule |
|---|---|---|
| `augment/backends/openrouter.py` | K3, then K1 | one branch `ac-k-harness`; K3 first; nobody else edits it |
| `augment/backends/reply.py`, `__init__.py` | K1 (only if an export is needed) | pinned by Kevin; covered by K5's re-pin |
| `augment/backends/uniformity.py`, `augment/backends/uniformity_manifest.py` | K1 | pure functions; no network, no key. The manifest checker moved to `uniformity_manifest.py` in `1992027` and is re-exported from `uniformity.py` |
| `experiments/harness/_live_spend.py` | K2 / K10 | shared live-spend helper for the two preflights (`1992027`) |
| `augment/backends/snapshots/` | K2 | new files only; the two existing ones stay byte-identical |
| `experiments/harness/llm_uniformity.json` | K1 (schema, existing variants), K2 (new variants) | outside Kevin's pinned set; K5 offers to pin it |
| `experiments/harness/check_snapshot_drift.py` | K1 | outside `scripts/` |
| `experiments/harness/k2_preflight.py`, `experiments/harness/evidence/k2_*.json` | K2 | evidence scanned before commit |
| `experiments/battery/openrouter_backend.mjs` | K1 | opt-in `strictProfile` only; the default path stays byte-identical |
| `models/zi_traders.py` | K4, only if adopted | additive and opt-in |
| `augment/manager.py` and Kevin's other original pinned files | nobody | untouched |
| `Projects/AgenticCapital/experiment1/**` | K9 (intake merge; then mechanical import-path edits only, each approved by Kevin) | Kevin's science; otherwise read-only |
| production package (K9 step 3, e.g. `experiments/production/`) | K9 | Screen admission, call ceilings, the pilot/confirmatory entry points, the model roster, `temperature` and `max_tokens` are pre-registered science choices. Any value we set is a **provisional science decision that Kevin reviews** |
| `integration/kevin-2026-09-30/K6-decisions-2026-09-30.md` | K6 | |
| `integration/kevin-2026-09-30/K2-conformance-table.md` | K2 | |
| `integration/kevin-2026-09-30/K4-run-period-spec.md` | K4 (only if adopted) | |
| `integration/P0-decisions-packet.md` | K6 | addendum only |
| `integration/harness-a12-v2-repin.md` | K5 | |
| `integration/memo-to-kevin-2026-09-30-early.md` | K8a | draft for Jim to send |
| `integration/memo-to-kevin-and-john-2026-09-30.md`, `Projects/AgenticCapital/STATUS.md` | K8 | |
| `tests/test_*.py` | the plan that adds them | new files only |
| `references/security-decisions.log.csv` | orchestrator | append only |
| `tmp/by-week/2026-W40/k-*.steps.csv`, `k-metaplan.plan.md` | orchestrator | Rule 9 tracking |

## 5. Gates

- **Human decisions:** see §2. Jim's recorded decisions (K6 §3, §4 R1–R10, §5 R11–R20) gate K1 step 5, K2
  step 4 and K5 step 1; Kevin approves or edits them afterwards through the K8a memo. K6-D5 gated K2's live calls.
  K6-D1 gated K4 (decided: defer).
- **Security (`@security`, plan review 2026-09-30: all plans CONDITIONAL, none HALTed, nothing cleared yet):**
  - K1: a header allowlist in the digests; a keyless, write-free drift check.
  - K2: a `.env` parser; `key=`, never in `os.environ`; a worst-case pre-call cap including retries; parsed
    `meta` only in evidence; a scan before commit.
  - K3: error text names fields, never values; the K8a memo asks whether the echoed key was real.
  - K5: a scan of every changed file; `.env` not staged; no force push; Jim's recorded approval.
  - K9 step 1 (the terms carried over from K7): a clean, keyless, offline worktree; a diff review for execution
    risk; path restriction; archive checks; the echoed-key scan.
- **Hygiene:** `@code-hygiene` on `ac-k-harness` before merge (Rule 2): PASS-with-findings (non-blocking). Its
  follow-ups are closed by `1992027` (the checker split into `uniformity_manifest.py`, the policy moved into the
  manifest's `allowed_exceptions` block, the shared `_live_spend.py`, a lazy `readKey()`). The post-merge
  code-review fixes (B1, B2, N1–N6) are in progress; the `@adversarial` and `@conflict-auditor` post-merge
  reviews are K10 step 7.
- **Spend:** only K2 spends. The cap is a **formula**: 2 × the worst case computed from the frozen snapshots'
  prices, with a **hard ceiling of $0.30**. It was approved by Jim on 2026-09-30 as a new approval, separate from
  the 2026-09-29 $1 approval, and is enforced in code before each call, against the worst case. The preflight
  ran 6 chat models × 4 calls + Jev × 1 = **25 calls**; the computed cap was $0.0335 (J2 had estimated about
  $0.10 with haiku); **actual spend $0.00425** (`usage.cost`, $0.00424895). The haiku t0 check (R20; K2 §9;
  K10 step 5) ran under its own `@security` clearance: 4 calls, $0.003037. Total spend under the K2 ceiling:
  **$0.007286 of $0.30**.
- **Re-pin discipline:** nothing is tagged until K1–K3 are complete, K4 is decided, and Jim's decisions are
  recorded. Kevin re-pins once only if K9 step 4 also lands before the tag; otherwise a second re-freeze is
  declared.

## 6. Verification ladder

1. Unit tests, including Kevin's reproductions as regression tests (K3) and every seeded manifest defect (K1).
2. Root `pytest` shows no new failures. The 18 failures already on `main` are listed in
   `../P1-merge-kevin-branches.plan.md` step 5.
3. `experiments/harness/a12_compat_check.py` against Kevin's real client, and byte-identity of `meta` on
   well-formed replies against Kevin's recorded receipts.
4. Strict-mode Python↔Node parity (chat and Jev); the battery's default path unchanged; the drift check.
5. The live preflight within the cap (K2).
6. After Kevin re-pins: their 136 tests and the control-identity check (K9 and Kevin's side).

## 7. Coordination protocol

- **Branches:** `ac-k-harness` (K3 → K1 → K2's snapshots, manifest rows and preflight evidence);
  `ac-k4-runperiod` (only if adopted, merged into `ac-k-harness`); `ac-k9-production`. Fetch `main` before each
  merge.
- **Rule 9:**
  - Pointer file: `tmp/by-week/2026-W40/k-metaplan.plan.md`.
  - Trackers: `k-metaplan.steps.csv` (this planning session) and `k-k1.steps.csv` to `k-k10.steps.csv` (K8a
    inside `k-k8`), generated from each plan's step table before any step runs.
  - Review cadence: the recorded P0–P6 deviation is reused. `@adversarial` and `@conflict-auditor` review every
    plan before implementation (done, v1 → v2) and at each merge-ready milestone. A step that changes scope
    triggers an immediate re-review.
- **Kevin's files:** read-only, except mechanical import-path edits that Kevin approves under K9. Anything
  touching Kevin's code, config or pre-registered keys is decided provisionally by Jim and put to Kevin in the
  K8a or K8 memo for approval or edit.
- **Science choices:** screen admission, call ceilings, the pilot/confirmatory entry points, the model roster,
  `temperature` and `max_tokens` are pre-registered science choices. Where K1, K2 or K9 sets them, they are
  labelled **provisional science decisions that Kevin reviews**.
- **Sending:** no agent sends anything to Kevin or John. Jim sends the K8a memo and the reply (K8).

## 8. Out of scope

- Paid Experiment 1 screens or runs.
- Edits to Kevin's simulation or configuration, except mechanical import-path edits approved by Kevin under K9.
- Setting pre-registered science choices (screen admission, call ceilings, the pilot/confirmatory entry points,
  the model roster, `temperature`, `max_tokens`) as final. Any value we propose is a provisional science decision
  that Kevin reviews.
- The capacity, rent and entry layer.
- P6 follow-ups not raised by this letter: splitting `model-hosts.mjs`, the DGA baseline, the
  `endojs-schelling` trace. (The lazy `readKey()` was brought in scope and done in K10 step 4, `1992027`.)
- The 18 test failures already on `main`.
- Smith (1982) verification (Kevin's).
- Bringing the battery's default Node/WASM path under the uniformity guarantee. It is declared outside the
  guarantee in K1.

## 9. Revision log (v1 → v2, 2026-09-30)

| Source | Finding | Change |
|---|---|---|
| `@adversarial` 1 | Kevin's agreement was sought only after the tag that depends on it | a K6 query to Kevin before the tag; **withdrawn in v3** (§10): Jim decides, Kevin approves or edits afterwards |
| `@adversarial` 2 | `reasoning` is not one of Kevin's pre-registered profile keys | new K6-D8 (Kevin) |
| `@adversarial` 3 | Raising `BackendError` on an invalid Jev reply turns an "unusable reply" into retried paid calls and a halt | K3 F3 now returns an empty reply with `reply_invalid`; K6-D9 lets Kevin choose; K5 lists the changes Kevin must accept |
| `@adversarial` 4, `@technical-validator` | The parity claim was overstated: Node sends `usage.include`, has no `reasoning`, and its Jev path differs | K1 X6: `strictProfile` covers chat, Jev and reasoning; the battery's default path is declared outside the guarantee |
| `@adversarial` 5 | The digest mixed code and parameters; it compared mutable state; it had no run- or process-level binding | K1 X2 (`params_digest` plus `context_digest`, frozen canonical bytes, headers and URL checked), X4 keyed by variant, X5 `assert_session` |
| `@adversarial` 6 | D2's premise does not hold for Jev | K6-D2 corrected; any cap on missing reports is set from K2's measurement |
| `@adversarial` 7 | Drift on price or status would force a re-tag | K1 X7 splits blocking from advisory fields; no automatic re-tag |
| `@adversarial` 8 | K4's deferral is sound; the config still reads `7cc1600` | the reference sha256 for `ac_sim.py` goes into K5; K6 and K7 note the config |
| `@technical-validator` | G1, G5 and F2 were misdescribed; the F4 test could not fail at the tag | K1 §1 and K3 §1 corrected; the F4 test targets `.profile` |
| `@security` | Conditions for K1, K2, K3, K5 and K7 | written into each plan and §5 |
| `@conflict-auditor` 1–14 | ID clashes, counts, branches, file owners, K5's gate, the P1 citation, who decides, spend approval, missing Rule 9 files, K7's close-out | IDs are now `K6-D*` and K1 uses `X*`; counts fixed (five answers; 5 chat models + Jev); branches and owners added; K5's gate includes K2 steps 7–9; citation fixed; "who decides" follows P0; D5 is a new approval; pointer file and per-plan CSVs added; K7 has its own close-out |

## 10. Current state (v5, 2026-09-30, after K10)

**Process.** Jim decides; Kevin approves or edits afterwards. The query to Kevin before the tag is withdrawn
(K6 step 5 is cancelled). Every decision is recorded as provisional in `K6-decisions-2026-09-30.md` §4 (R1–R10)
and §5 (R11–R20). The K8a memo (`../memo-to-kevin-2026-09-30-early.md`) and its covering message
(`../message-to-kevin-2026-09-30.md`) were sent by Jim, and the work was pushed (`402f426`, R10). **Kevin has not
yet approved or edited the provisional decisions or K-a..K-e.**

**Kevin's letters (2026-09-30):** red-team round 8 is on hold. Jim takes over the production layer, then
converges it (R7, plan K9; K7 superseded). v11 (`251b39c`, 136 tests) is merged as-is at `7a22221` and pushed
(`402f426`). Kevin then sent the round-6/7 reproduction inputs as a branch (`81e58b9`), with no written approval
or edit of the decisions.

**K10 (Kevin's reply and the remaining work; `K10-kevin-reply-and-remaining-work.plan.md`):**
- **Repro merge (step 1):** `81e58b9` merged `--no-ff` as sent at `679203d` (8 files). Kevin's 136/136 tests
  pass keyless and offline. `@security` CONDITIONAL PASS, with a do-not-run note: Kevin's two `repro.py` scripts
  are never executed here.
- **Regression tests (step 2, `363bb38`):** built from Kevin's verbatim round-6/7 witnesses. Two new source
  fixes: `check_profile` validates `reasoning` values, and a key echoed into `meta` strings is scrubbed.
- **Temperature evaluation (step 3, `K10-temperature-evaluation.md`):** T=1 is defensible but no longer
  clearly better than T=0 for the current roster. Keep it only if Kevin pre-registers a T=0 robustness rule,
  screens at both temperatures (or declares that the t0 cells inherit the T=1 screen), and labels Jev. For
  Kevin's decision.
- **Code-hygiene refactor (step 4, `1992027`):** the manifest checker moved to
  `augment/backends/uniformity_manifest.py` (re-exported from `uniformity.py`); the exception policy moved out of
  code into the manifest's `allowed_exceptions` block; a shared `experiments/harness/_live_spend.py`; a lazy
  `readKey()` in `openrouter_backend.mjs`. This closes the `@code-hygiene` follow-ups.
- **Haiku t0 live check (step 5 = K2 step 10; wrapper `53549ad`, evidence `2df4b73`):** PASS. Bedrock accepted
  temperature 0 alone with no 400, served as Amazon Bedrock, with no thinking output. 4 calls, $0.003037
  (`experiments/harness/evidence/k10_haiku_t0_2026-09-30.strings.md`). Total spend under the K2 ceiling:
  $0.007286 of $0.30.
- **P0 addendum (step 6):** `../P0-decisions-packet.md` §F, eight rows: Kevin's five answers to open packet rows,
  plus three items already decided (K6-D2, K6-D1, K6-D6).
- **Post-merge code-review fixes (in progress):** B1 (`curl -q`), B2 (an independent sha256 pin of the
  `allowed_exceptions` policy in a code-reviewed file), N1–N6. Then K10 step 7 (`@adversarial`,
  `@conflict-auditor` post-merge reviews) and step 8 (commit and push).

**The strict parameter standard (R1, R2, R11, R15; K1 §8):**
- One full parameter set for every model, with no declared deviations; conditions `core` (temperature 1.0) and
  `t0` (temperature 0.0).
- Values a provider fixes are recorded with a source and must conform. A value that cannot be determined fails
  (R11).
- **Three policy-exception groups** approved by Jim: Claude `seed` and `min_p` (R12, R17); gpt-4o-mini `top_k`
  and `min_p` (R18); haiku `top_p` at t0 only (R20). The manifest's `policy_exceptions` holds five entries and
  its `allowed_exceptions` block seven rules; both express these three groups. The Claude rules also admit
  `provider_name` "Anthropic" (first-party), which R11 would still reject today on `top_k` (K1 §8).
- Seed rule R15: seed = H(run seed, agent id, period, call number within the run).
- Precision must match (fp8 for the open-weights models). A GA-decided parameter may run at a default the
  modeler has blessed.
- **Provisional roster** (`K2-conformance-table.md` rev 3): llama-3.1-8b, mistral-nemo and
  mistral-small-3.2-24b @ `deepinfra/fp8`; gpt-4o-mini @ `openai` (R13, R18); claude-haiku-4.5 @
  `amazon-bedrock/global` (R17, R20); Jev as its own declared condition. qwen3-14b was removed after the
  preflight (R19).

**Plan table (current):**

| Plan | State |
|---|---|
| K1 | Code done; refactor `1992027`. Open: steps 8–11; the B2 policy pin (in progress) |
| K2 | Steps 1–10 done: the conformance exploration (rev 3), the live preflight (25 calls, $0.00425 of a $0.0335 cap) and the haiku t0 check (4 calls, $0.003037) |
| K3 | Code done (F3 per R8); regression tests from Kevin's witnesses `363bb38`; hygiene follow-ups closed by `1992027` |
| K4 | Deferred (J1); parked |
| K5 | Sequenced after K9 steps 3–4. Convergence commits change `CODE_ID`, so Kevin re-freezes once only if K9 step 4 lands before the tag; otherwise a second re-freeze is declared |
| K6 | The query to Kevin is cancelled; D1–D9 and R1–R20 recorded as provisional; P0 addendum done (§F). Step 6 waits on Kevin |
| K7 | Superseded by K9 step 1 |
| **K8a** | Sent by Jim; pushed (`402f426`). A follow-up message is drafted for Jim (`../message-to-kevin-2026-09-30-followup.md`) |
| K8 | The reply memo records Kevin's responses to K8a and closes out |
| **K9** | Steps 1–2 done. Step 3 waits on Kevin's approval of K-a to K-e |
| **K10** | Steps 1–6 done; step 7 in progress (post-merge review fixes underway); step 8 pending |

**Order now:** see §3's lanes.
