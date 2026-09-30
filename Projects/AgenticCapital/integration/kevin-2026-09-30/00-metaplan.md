# Metaplan: response to Kevin's round-7 letter (2026-09-30)

- **Date:** 2026-09-30 · **Owner:** baseAgent orchestrator for James Caton (harness) · **Status:** REVISED v3 (see §10; supersedes
  v2 where they differ). Was REVISED v2
  (after `@adversarial`, `@conflict-auditor`, `@technical-validator` and `@security` plan reviews, 2026-09-30;
  revision log in §9). **Jim's decisions recorded 2026-09-30** (`K6-decisions-2026-09-30.md` §3 and §4 R1–R10,
  all provisional; Kevin approves or edits them afterwards through the memo). Plan consequences in K1 §8, K2 §9,
  K5 §3, K9. Approved to start: K3 (all four fixes; done, commit `88122d3`), K2 steps 1–2 (snapshots; done,
  commit `171b144`), and K2's conformance exploration (in progress).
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
| L8 | **Before any screen:** snapshots for `mistral-nemo`, `qwen-2.5-7b`, `gpt-5-nano` and the frontier model (probably `claude-haiku-4.5`, reasoning off), plus the provider and model strings each API reports | harness deliverable plus a capped live preflight | K2 |
| L9 | **Before any screen:** Jim's decision on A12 item 7 (`run_period`), ideally in the same commit. Deferring it is acceptable | Jim's decision, then optional implementation | K6-D1, K4 |
| L10 | Kevin sends the updated experiment folder after round 8 | intake. Round 8 is on hold (Kevin's second letter); the K8a memo asks Kevin to push v11 now | K9 step 1 (K7 superseded) |
| L11 | Hayek: Kevin will find out what Smith's complete-information subjects saw | nothing for us; registry rows stay `build` | K6 (record) |

**Operator directive (Jim, 2026-09-30):** build mechanisms that keep **LLM parameters uniform across
execution**. Every call, run, worker process and covered code path sends exactly the frozen, reviewed
parameters. Under Jim's strict standard (R1), every model is held to one full parameter set. A value the
provider fixes is recorded with its source and must equal the standard; otherwise the model is substituted.
**This is K1.** It works through these mechanisms:
- a deep freeze;
- a two-digest seal checked before every call;
- a manifest of variants, keyed by (model, profile variant), with `provider_fixed` values, conformance checks
  and path coverage;
- a session assertion for each worker;
- strict-mode Python↔Node parity;
- a drift check with blocking and advisory fields.

## 2. The plans

| Plan | Scope | Main outputs | Waits for |
|---|---|---|---|
| **K1** LLM parameter uniformity | The mechanisms above; the expected-service checker; README ceiling | `openrouter.py`, `augment/backends/uniformity.py`, `experiments/harness/llm_uniformity.json`, `check_snapshot_drift.py`, Node `strictProfile` (opt-in), tests | K3 (code); Jim's recorded decisions (R1, R2, R5, R9: the standard's values) |
| **K2** Snapshots and conformance exploration | Four snapshots; pin criteria; the conformance table and substitution proposals; a capped preflight on conforming pairs (which also measures missing reports on cache hits); the strings table | 4 snapshots, `K2-conformance-table.md`, `k2_preflight.py`, evidence JSON, strings table | Jim's recorded decisions (K6 §3 J2; §4 R1–R6), K1 |
| **K3** Backend source fixes | F1–F4; an invalid Jev reply becomes an empty reply plus `meta.reply_invalid` (R8) | `openrouter.py`, `tests/test_openrouter_k3.py` | done (commit `88122d3`) |
| **K4** A12 item 7 | Decision memo; deferred (J1) | decision | K6-D1 (decided: defer) |
| **K5** One tag and re-pin | `harness-a12-v2` bundling K1–K3 (+K4 if adopted); regression; security scan; manifest, including the changes Kevin must accept | tag, `../harness-a12-v2-repin.md` | K1–K4, Jim's recorded decisions, K9 steps 3–4 sequencing, Jim's approval to push |
| **K6** Decisions | P0 addendum (five answers); decisions K6-D1 to D9 and R1–R10, all provisional. The pre-tag query is withdrawn | P0 addendum, `K6-decisions-2026-09-30.md` | Jim |
| **K7** Round-8 folder intake | **Superseded by K9 step 1** (R7). Its security terms carry over to that intake | — | — |
| **K8a** Early memo | A short memo for Jim to send: asks Kevin to push v11 now; proposes the production/science seam; lists the provisional decisions so far; asks for the round-6/7 reproduction inputs and whether the echoed key was real | `../memo-to-kevin-k8a-2026-09-30.md` (draft) | K6 §4 |
| **K8** Reply and close-out | Reply memo (Jim sends it), STATUS, summary, final `@conflict-auditor` | memo, summary | K5, K6 |
| **K9** Production-layer takeover | Take over Experiment 1's production layer, then converge it with the harness (R7) | `K9-production-science-seam.md`, production package, convergence commits | K8a (step 1), then K1, K3, K5 sequencing |

**Decisions (defined in K6):** Jim decides every one. All are provisional, and Kevin approves or edits them
afterwards through the K8a and K8 memos.
- K6-D1 (item 7), K6-D5 (spend cap), K6-D2 (unreported provider), K6-D3a/b/c (the standard, digests in `meta`,
  explicit values), K6-D4 (provider pins), K6-D6 (Jev sentence), K6-D7 (frontier model), K6-D8 (`reasoning`
  profile key), K6-D9 (invalid Jev reply).
- Round 3: R1–R10 (`K6-decisions-2026-09-30.md` §4), which govern where they differ from the above.

## 3. Dependencies and order

```
K6 (Jim decides, provisionally: §3, §4 R1–R10) ──► K8a early memo (Jim sends) ──► Kevin approves or edits
K2 steps 1–2 (snapshots, done) ──► K2 conformance table ──► substitutions (Jim decides)
K3 (done) ──► K1 (seal, manifest schema, conformance, parity, drift) ──► K2 steps 4–9 (profiles, preflight) ◄── Jim's decisions, D5
K8a ──► Kevin pushes v11 ──► K9 step 1 (intake) ──► K9 steps 2–4 (seam, move, converge)
K1 + K2 + K3 + K9 steps 3–4 ──► K5 tag harness-a12-v2 (push after Jim approves) ──► K8 reply
```

The lanes:
- **Done:** K3; K2 steps 1–2.
- **Now:** K2's conformance table; the K8a memo draft.
- **After K3:** K1's code.
- **After Jim's recorded decisions and K1:** K2's profiles and the live preflight on conforming pairs.
- **After K8a and Kevin's push:** K9 steps 1–4.
- **Last:** K5. Kevin re-freezes once only if K9 step 4 lands before the K5 tag; otherwise a second re-freeze is
  declared (K9 §2).

## 4. Shared-file map

| File or area | Owner | Rule |
|---|---|---|
| `augment/backends/openrouter.py` | K3, then K1 | one branch `ac-k-harness`; K3 first; nobody else edits it |
| `augment/backends/reply.py`, `__init__.py` | K1 (only if an export is needed) | pinned by Kevin; covered by K5's re-pin |
| `augment/backends/uniformity.py` | K1 | new; pure functions; no network, no key |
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
| `integration/memo-to-kevin-k8a-2026-09-30.md` | K8a | draft for Jim to send |
| `integration/memo-to-kevin-and-john-2026-09-30.md`, `Projects/AgenticCapital/STATUS.md` | K8 | |
| `tests/test_*.py` | the plan that adds them | new files only |
| `references/security-decisions.log.csv` | orchestrator | append only |
| `tmp/by-week/2026-W40/k-*.steps.csv`, `k-metaplan.plan.md` | orchestrator | Rule 9 tracking |

## 5. Gates

- **Human decisions:** see §2. Jim's recorded decisions (K6 §3, §4) gate K2 step 4 and K5; Kevin approves or
  edits them afterwards through the memo. K6-D5 gates K2's live calls. K6-D1 gates K4.
- **Security (`@security`, plan review 2026-09-30: all plans CONDITIONAL, none HALTed, nothing cleared yet):**
  - K1: a header allowlist in the digests; a keyless, write-free drift check.
  - K2: a `.env` parser; `key=`, never in `os.environ`; a worst-case pre-call cap including retries; parsed
    `meta` only in evidence; a scan before commit.
  - K3: error text names fields, never values; the K8a memo asks whether the echoed key was real.
  - K5: a scan of every changed file; `.env` not staged; no force push; Jim's recorded approval.
  - K9 step 1 (the terms carried over from K7): a clean, keyless, offline worktree; a diff review for execution
    risk; path restriction; archive checks; the echoed-key scan.
- **Hygiene:** `@code-hygiene` on `ac-k-harness` before merge (Rule 2).
- **Spend:** only K2 spends. The cap is a **formula**: 2 × the worst case computed from the frozen snapshots'
  prices, with a **hard ceiling of $0.30** (5 chat models × at most 4 calls, plus Jev × 1). It was approved by
  Jim on 2026-09-30 as a new approval, separate from the 2026-09-29 $1 approval. It is enforced in code before each call, against
  the worst case, and actual spend is reported.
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
  - Trackers: `k-metaplan.steps.csv` (this planning session) and `k-k1.steps.csv` to `k-k9.steps.csv` (K8a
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
- P6 follow-ups not raised by this letter: a lazy `readKey()`, splitting `model-hosts.mjs`, the DGA baseline,
  the `endojs-schelling` trace.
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

## 10. Revision v3 (2026-09-30, later): Jim's round-3 decisions and Kevin's second letter

**Process.** Jim decides; Kevin approves or edits afterwards. **The query to Kevin before the tag is withdrawn**
(K6 step 5 is cancelled). Every decision is recorded as provisional in `K6-decisions-2026-09-30.md` §4, and the
K8a and K8 memos ask Kevin to approve or edit them all. The gates on K2 step 4 and K5 step 1 wait on **Jim's
recorded decisions**.

**Kevin's second letter (2026-09-30):**
- Red-team round 8 is on hold; the design has been stable since round 3.
- Kevin asks who owns the production layer. **Jim: take it over, then converge** (R7). This becomes the new
  plan **K9**.
- **K7 is superseded** by K9 step 1: Kevin pushes v11 (136 tests) now, and it is taken in on K7's security terms.
- The four backend fixes (K3), item 7 (K4) and the snapshots (K2) stand.

**The strict parameter standard (R1, R2):**
- One full parameter set for every model, with no declared deviations.
- Values a provider fixes are recorded and must conform to the set.
- Precision must match (fp8 for the open-weights models).
- A GA-decided parameter may run at a default the modeler has blessed.
- Upfront exploration at experiment setup. **K2 is now that exploration** (K2 §9: the conformance table and
  substitution proposals). K1 §8 replaces `deviations` with `provider_fixed` and conformance checks.

**Updated plan table:**

| Plan | Change |
|---|---|
| K1 | §8: strict standard; `provider_fixed` + conformance; provider lists; seed rule R9 |
| K2 | §9: upfront conformance exploration; the pins R3, R5, R6; a qwen substitute needed (R4) |
| K3 | F3 now decided (R8: an empty reply plus a marker), so all four fixes can proceed |
| K4 | deferred (J1) |
| K5 | also sequenced with K9 steps 3–4. Convergence commits change `CODE_ID`, so Kevin re-freezes once only if K9 step 4 lands before the tag; otherwise a second re-freeze is declared |
| K6 | the query to Kevin is cancelled; decisions are recorded as provisional |
| K7 | superseded by K9 step 1 |
| **K8a** | new, K8 §0: an early memo for Jim to send. It asks Kevin to push v11 now, proposes the production/science seam, lists the provisional decisions so far, and asks for the round-6/7 reproduction inputs and whether the echoed key was real |
| K8 | the reply memo carries every provisional decision for approval or edit, and Kevin's responses to K8a; the branches are **pushed with the memo** (R10) |
| **K9** | new: take over the production layer, then converge. Step 1 depends on K8a, not K8 |

**Order now:**
- Done: K3 (all four fixes, `88122d3`); K2 steps 1–2 (snapshots, `171b144`).
- Now: K2's conformance table (from the snapshots and provider documentation); the K8a memo draft.
- Then: K1.
- Then: the preflight on conforming pairs.
- In parallel, after K8a and Kevin's push: K9 steps 1–2.
- Then: K9 steps 3–4, then K5, so that Kevin re-freezes once (else a second re-freeze is declared).
