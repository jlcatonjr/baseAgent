# P11: Experiment 2 tool arm in production (S1 offer / S2 finish)

*Status: v3, approved by Jim on 2026-11-16 with all recommended defaults (METAPLAN §9) · 2026-11-16 · item #11 of REMAINING_ITEMS.md
(EV 1; 0 unless P01 X4a registers a tool arm) · owner group E (Experiment 2). **Conditional:** start only after X4a,
X15 and X18 are decided.*

## 1. Problem and evidence
**Experiment 1's pins.** Experiment 1 is closed. It reproduces from `exp1-v1.0` with v20 → `v0.2.7` and v22 →
`v0.2.9` (`experiment1/REPRODUCING-v1.0.md:8,25-33`). Neither wheel contains `tool_chat.py` users or the script files.
On `dev/main` Experiment 1's closure includes the script files (`ac_sim02.py:102`), which is expected and allowed
(`integration/decisions-2026-11-06-exp1-closed-and-2.0.md:34-38`). P02a's X-E1 check must still pass after this plan.

**The facts:**
- **No production tool path.** A tools-on card calls `model_cap.ask_tool` (`augment/script/decide.py:65-66`), which
  runs `backend.answer_with_tools` as one mediated call (`augment/manager.py:132-135,293-299`). No production backend
  implements it:
  - `augment/script/verify.py:89-91` is a **recording wrapper** that delegates to its inner backend;
  - the test doubles are in `tests/test_script_seams.py:48,91`.
- **A live implementation exists, and must not be reused.** `experiments/battery/run_inloop.py:156-175` makes up to 3
  turns with **one** spend check before the loop and no journal per request.
- **The sealed backends need their own caller.** `ToolChat` (`augment/backends/tool_chat.py:189-220`) seals S1
  (`OfferBackend`, `max_tokens = tool_max_tokens ≤ 64`) and S2 (`FinishBackend`), and leaves S1 → tool → S2 to a
  caller that reserves before each request (lines 17-20; `tool-arm-design.md:50-64`).
- **The decider is one request per attempt.** `Decider.decide` (`baseagent/production/decider.py:103-174`) and replay
  (`343-372`) handle one request per opportunity.
- **`backend_for` builds no tool backend.** It builds only `JevBackend` or `ChatBackend`
  (`baseagent/production/llm_runner.py:2198-2216`, `cls` at 2215).
- **The manifest belongs to Experiment 1's identity.** `llm_uniformity.json` and `uniformity_manifest.py` are in
  `HARNESS_FILES` (`baseagent/production/identity.py:30-31`) and in `V02_HARNESS_DATA` (`identity.py:281`). The gate
  reads one fixed path (`baseagent/production/conformance.py:33-34`). The checker admits only `chat` and `jev`
  backends and `STANDARD_PARAMS` (`uniformity_manifest.py:51-52,81`).
- **Pricing (R28)** treats any `tools` or `tool_choice` as able to trigger cache, search and modality charges, and any
  non-plain-string message as able to trigger cache and modality charges (`llm_runner.py:2314-2328`). R28 is Kevin's
  spending rule (`llm_runner.py:2261`).
- **The S1 reply's `tool_calls` survive mediation in `meta`** (`tool_chat.py:99-112`; `manager.py:305-308`).

## 2. Goal and non-goals
**Goal:** one tools-on decision = one journaled exchange (`xid`). Every request is gated, reserved, journaled before
the call and settled. Replay and resumption rebuild both requests and the draw, and a manifest covers both shapes.

**Non-goals:**
- multi-draw rules (item #14);
- no paid calls;
- no change to the bytes of Experiment 1's `ChatBackend` (`tests/test_tool_chat.py:43`).

## 3. Design
1. **The exchange** (new `baseagent/production/tool_decider.py`; `Decider` unchanged). `ToolDecider.decide_tool(ctx,
   text, ps, specs, tool_exec)`:
   1. Check `specs` equals the sealed tools.
   2. **S1:** `gate.before_request` (at `tool_max_tokens`), then `req{rid, xid=rid, stage:'S1', ps, tools_sha}`, then
      the offer handle, then `recv{…, meta.tool_calls, usage}`.
   3. `ToolChat.call`: no call means the S1 reply is the answer; a malformed or doubled call writes
      `tool{xid, refused}` and gives no quote, with no S2.
   4. **The tool:** `tool_exec`, the card's executor (`augment/script/card.py:203-228`: exact arguments, one call, the
      trader's own stream). Then `tool{xid, name, args, result}`, written **before** S2.
   5. **S2:** `before_request` (at `max_tokens`), then `req{rid', xid, stage:'S2', bundle_sha}`, then the finish
      handle, then `recv`.

   Every exception is wrapped in `ScriptHalt`, per P03.
2. **Retries.** S1 is retried as today. S2 is retried **alone**, with the same bundle: the draw is never repeated.
3. **Replay and resumption.** `RecordedToolClient`, plus additive `xid` grouping in `journal.py` (`journal_state`,
   `_max_rid`). Replay re-executes the tool on the replayed stream and requires the recorded arguments and result.
   Each of the five stop points has a defined resume.
4. **Custody** (P03's adapter, whichever option @security chose): two inner handles per trader (offer, finish) over
   `ToolChat`'s backends, each budgeted.
5. **`backend_for`** (`llm_runner.py:2198-2216`): a `ToolChat` branch for a profile carrying the `TOOL_KEYS`
   (`tool_chat.py:33`). It checks `tool_max_tokens` against the configuration's declared keys.
6. **Manifest. Default: a separate Experiment 2 manifest.**
   - `experiments/exp2/llm_uniformity_exp2.json`, plus its own policy pin `experiments/exp2/uniformity_policy_pin_exp2.py`.
   - `conformance.py` gains an additive `manifest_path` and `policy_pin_path`, taken from the bound driver (the
     defaults are today's paths).
   - `identity.v02_data_files` gains an additive `extra=()`, keyed by repository path.
   - Reasons for a separate file:
     - Experiment 1's manifest bytes and policy hash don't move;
     - its `HARNESS_FILES` contents stay stable;
     - each experiment's approval binds only its own manifest;
     - Experiment 2's policy exceptions can't leak into Experiment 1's gate.
   - `uniformity_manifest.py` needs mechanism edits either way, all additive. Existing entries must re-verify byte for
     byte:
     - `_BACKENDS += tool_offer, tool_finish`;
     - the tool keys are checked by `tool_chat._check_tools`;
     - both digests are checked per entry;
     - a `tool-core` condition is added, whose S1 `max_tokens` standard is `tool_max_tokens`.
7. **Pricing and the roster.**
   - S1 sends `tools`, so R28 marks cache, search and modality reachable.
   - S2 also has a **non-plain-string message** (the assistant turn has `content: null` and `tool_calls`,
     `tool_chat.py:133-137`), so cache and modality are reachable *independently of tools*.
   - For any model whose pinned tariff prices `image`, `audio`, `web_search` or `input_audio_cache`
     (`TARIFF_ZERO`/`TARIFF_UNREACHABLE`, `llm_runner.py:2260,2272-2273`), `pricing_for` then refuses or must bound them.
     For example, the 5 October gemini-2.5-flash-lite case priced audio and image (`llm_runner.py:2267-2270`). Such
     models **drop out of the tool arm** unless:
     - R28 is narrowed with evidence (search: a sealed single function tool, with no `plugins`, `web_search_options`
       or `:online`); or
     - the components are priced.
   - The preflight lists the affected models per X12 and X18.
8. **Identity.** The driver imports `augment.backends.tool_chat` (absent from today's closure). P02's closure test is
   extended to include it.

## 4. Steps
| step | agent | action | inputs | outputs | depends_on |
|---|---|---|---|---|---|
| 1 | @orchestrator | Rule 9 plan, once X4a, X15 and X18 are decided | P01 | plan | P01 |
| 2 | @orchestrator | `tool_decider.py` and its tests | P03 | code | P03 |
| 3 | @orchestrator | the two-handle custody, and `xid` in `journal.py` | 2 | code | 2 |
| 4 | @orchestrator | `backend_for` branch; Experiment 2 manifest, pin and conformance parameters | 1 | code, json | 1 |
| 5 | @orchestrator | `request_features` and `pricing_for`; the roster-effect report (offline preflight) | 4 | code, report | 4 |
| 6 | @security | manifest and pin, and R28 (Kevin approves R28); a decisions-log row | 2-5 | ruling | 5 |
| 7 | @adversarial, @code-hygiene | review | 2-5 | findings | 5 |
| 8 | @orchestrator | PR to `dev/main`, CI green | 6, 7 | PR | 7 |
| C1 | @orchestrator | closing block (standard, every plan): merge `origin/dev/main` in; resolve any `references/security-decisions.log.csv` conflict append-only (dev/main's exact bytes plus this branch's own rows; verify 0 lines removed) | branch | merged branch | 8 |
| C2 | @orchestrator | regenerate artifacts: `python -m augment.script check` and `docs`, `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer | C1 | regenerated files | C1 |
| C3 | @orchestrator | full pytest with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17) | C2 | log | C2 |
| C4 | @orchestrator | X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) run **locally** before the PR, log attached to it; it needs the pinned wheels and is not a CI job | C3 | log | C3 |
| C5 | @orchestrator | once P09 has landed: `tests/test_public_site_exposure.py` green; role nouns, not personal names, in docstrings and CHANGELOG bullets | C3 | pass | C3 |
| C6 | @orchestrator | merge with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the exact head; any security-log merge append-only, 0 lines removed | C4, C5 | merge | C4, C5 |
| C7 | @conflict-auditor | close-out | C6 | findings | C6 |
| C8 | @work-summarizer | daily summary in `workSummaries/daily/` (Rule 10) | C7 | summary | C7 |

## 5. Files touched
- **create:**
  - `baseagent/production/tool_decider.py`;
  - `experiments/exp2/llm_uniformity_exp2.json`, `experiments/exp2/uniformity_policy_pin_exp2.py`;
  - `tests/test_tool_decider.py`, `tests/test_tool_manifest.py`.
- **edit:**
  - `baseagent/production/script_custody.py` (P03);
  - `baseagent/production/journal.py`;
  - `baseagent/production/llm_runner.py` (`backend_for`, `request_features`, `pricing_for`);
  - `baseagent/production/conformance.py` (path parameters);
  - `baseagent/production/identity.py` (`v02_data_files` `extra`);
  - `augment/backends/uniformity_manifest.py`;
  - `Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py` (exists before this plan: created by P03);
  - `Projects/AgenticCapital/experiment2/config/experiment2_v0.json` (created by P02 machinery, edited by P03);
  - `tests/test_exp2_identity.py` (exists before this plan: P02 machinery's §5 creates it; this plan extends the
    closure test to `augment.backends.tool_chat`);
  - `CHANGELOG.md`, `STABILITY.md` (additive bullets; role nouns);
  - `references/security-decisions.log.csv` (@security).
- **not edited (by default):** `experiments/harness/llm_uniformity.json`, `experiments/harness/uniformity_policy_pin.py`.
- **forbidden as a source:** `experiments/battery/run_inloop.py` (read only, for the contrast).

## 6. Acceptance
- **Request order.** `req S1 → recv S1 → tool → req S2 → recv S2` under one `xid`, with two reservations, each
  settled.
- **Bad calls.** A direct answer sends no S2. A bad, unoffered or double call sends no S2 and gives no quote.
- **Halts.** Every decider exception halts the run (P03's per-type tests, repeated for each stage).
- **Kill and resume** at each of the five boundaries: the same stream and the same draw, never repeated; an S2 retry
  reuses the bundle.
- **Replay.** It reproduces every event; a tampered result or bundle raises `ReplayMismatch`.
- **Parity.** An obedient client with the tool equals the plain ZI-C and ZI-U runs (live draws).
- **The Experiment 2 manifest passes.** Each of these fails:
  - a changed tool;
  - a changed `tool_choice`;
  - a changed `tool_max_tokens`;
  - a changed S2 shape.
- **Experiment 1's manifest stays as it is.** Its bytes, `policy_sha256` and every entry's digests are unchanged, and
  `ChatBackend`'s digests are unchanged.
- **Pricing.** The offline pricing check runs on the tool profile, and the roster report lists the excluded models.
- **No regressions.** X-E1 (P02a) passes for v20 and v22, and the full suite passes.
- **Public-site exposure.** `tests/test_public_site_exposure.py` (P09) is green on the PR head; new docstrings
  (`tool_decider.py`, the manifest and conformance parameters) and CHANGELOG bullets use role nouns, not personal names.
- **Identity-freeze gate.** This PR changes the Experiment 2 closure (it adds `augment.backends.tool_chat`), so the
  Experiment 2 approval is minted only after it merges, never before.
- **Closing block (standard, every plan).**
  - `origin/dev/main` merged in last; the regenerated artifacts (`python -m augment.script check|docs`,
    `scripts/build_api_site.py`, `figures/dags/build_all.py` with the evidence re-pointer) are committed and clean;
  - the full suite passes with `--basetemp="${TMPDIR:-/tmp}/pytest-<slug>"` (outside the repository; corrected 2026-11-17);
  - X-E1 (`experiments/exp2/check_exp1_identity_unchanged.py`) passes for v20 and v22, run locally before
    the PR, with its log attached (it needs the pinned wheels; it is not a CI job);
  - once P09 has landed, `tests/test_public_site_exposure.py` is green, with role nouns, not personal names,
    in docstrings and CHANGELOG bullets;
  - merged with `gh pr merge --merge --match-head-commit <sha>` after every required check is green on the
    exact head;
  - every security-log merge is append-only: dev/main's exact bytes plus this branch's own rows, with 0 lines
    removed (checked);
  - @conflict-auditor has closed out, and @work-summarizer has updated the daily summary (Rule 10).

## 7. Governance
- Rule 9.
- `dev/main` by PR.
- @security, with a decisions-log row (C-5 toward `main`); Kevin approves the R28 change.
- Experiment 1 is unchanged: its manifest is not edited, and X-E1 passes.
- **Identity-freeze gate:** when this plan runs, it is the last closure-touching merge; the Experiment 2 approval is
  minted after it, and P10a#2 follows.
- D9: fixtures only.
- **No paid calls.** A live S1/S2 probe needs Jim's go for each run, and the approval's spend cap per run.

## 8. Decisions needed from Jim (and Kevin)
1. **Journal shape.** (a) per-request `rid`s grouped by `xid`; (b) one `req`. Default **(a)**.
2. **Manifest.** (a) a separate Experiment 2 manifest and pin; (b) extend Experiment 1's. Default **(a)**, for the
   reasons in §3.6.
3. **S1's `max_tokens`.** (a) a `tool-core` condition; (b) a policy exception per model. Default **(a)**.
4. **R28 for tools.** (a) narrow search only, with evidence; (b) price all three. This is Kevin's science and spend
   call: options are given neutrally, and the roster report informs it.
5. **Budget unit.** (a) two handles, each budgeted in calls; (b) a budget per decision. Default **(a)**.
6. **S2 retry.** (a) S2 alone; (b) restart the exchange. Default **(a)**: a restart redraws.

## 9. Risks
- **The roster shrinks** under R28 (§3.7).
- **Parallel tool calls or reasoning on S1** are refused, and are reported by model.
- **Conformance path parameters could be mis-bound.** A test binds the Experiment 1 driver and asserts the default
  paths.

## 10. Estimate
K4, about 4–5 sessions. It depends on P03 and P02, and is gated by X4a, X15 and X18. It runs after P03 merges (shared
files: `script_custody.py`, `llm_runner.py`, the driver, the configuration). It touches `identity.py` after P02.
- **Metaplan v2 wave:** W4, only if X4a = tools. If it is skipped, the identity freeze and P10a#2 proceed after W3.
- **Rule 9 passes:** 16 steps including the closing block C1–C8, so 15 passes of the remaining steps through @adversarial and 15 through @conflict-auditor (30 read-only reviews), one after each step but the last.


## Changes after audit
| Finding | Fix |
|---|---|
| Experiment 1's wheel and closure unstated | §1 pins paragraph; X-E1 in acceptance |
| `verify.py:89` called a double | corrected: a recording wrapper that delegates |
| `run_inloop.py:156` live implementation not cited | cited; reuse forbidden (3 turns, one spend check) |
| The manifest and checker are in `HARNESS_FILES` (`identity.py:30-31`) | default is a separate Experiment 2 manifest, with reasons; Experiment 1's manifest bytes are checked unchanged |
| `backend_for` missing | the `ToolChat` branch is in the design and the files touched |
| Roster effects of S2's message shape and the priced modalities | §3.7, plus a roster report |
| Spend cap per run; R28 is Kevin's | in governance and §8.4 (neutral) |

## Changes after metaplan audit
- §6: acceptance adds `tests/test_public_site_exposure.py` green and role nouns (not personal names) in docstrings and
  CHANGELOG bullets.
- §6, §7: the identity-freeze gate (the approval is minted after this plan's merge when it runs).
- §5: `ac_sim_exp2.py` and `tests/test_exp2_identity.py` listed as edited, with their creators (the driver by P03; the
  identity test by P02 machinery, per P02 §5); `CHANGELOG.md` and `STABILITY.md` added.
- X-E1 attributed to P02a.
- §4, §6: the standard closing block (C1–C8); §10: metaplan v2 wave (W4, conditional) and the Rule 9 pass count.
