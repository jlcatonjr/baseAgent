# Changelog

All notable changes to baseAgent are documented here. The format follows
Keep a Changelog (version 1.1.0); see `STABILITY.md` for what is public. Release `1.4.0`
is the first public release of baseAgent.

## [1.4.4] - 2027-01-02

Patch release of baseAgent (`1.4.4`) on the `1.4` line: wording only, no behaviour change.

### Changed
- **Wording: "Known boundary"**: the section that states what least authority does not guarantee (in Python it is
  discipline plus trust, not a runtime boundary) is now called "Known boundary" everywhere: the Stability, Concepts,
  Security model, Known limitations, Who it is for and landing pages, the classic explorer's Why view, the API
  reference (from the docstrings it is built from), the Endo.js port, and test docstrings. Its anchors are now
  `#known-boundary` (Stability) and `#the-known-boundary` (Concepts), and every link was updated; two tests were
  renamed to match (`test_known_boundary_reflection_can_reach_backend_in_python`,
  `test_known_boundary_pola_is_discipline_not_boundary`).

## [1.4.3] - 2027-01-01

Patch release of baseAgent (`1.4.3`) on the `1.4` line, adding the Why baseAgent view, merging the classic
explorer into one page with six views, and moving the toolchain to `agentteams v1.8.0` and `mathAgents v1.5.0`.

### Added
- **Why baseAgent view (`docs_src/explorer/why-data.mjs`, `why.js`, `docs_src/landing/why-view.mjs`)**: a tab on the
  landing app and in the classic explorer that explains what baseAgent is for.
  - One shared catalogue of 42 features across 8 architectural domains, each tagged with its stability tier.
  - Five failure modes of LLM-integrated agent-based models (`FM-1` to `FM-5`) mapped to the positioning clusters
    `C-1` to `C-5`, a table of nine known limits (`R-1` to `R-9`), and five operating risks.
  - Every API link in the catalogue is checked against the generated `api.json`.
- **One classic explorer with six views**: API browser, Endowments, Models, Manuscripts, Message Bus, Why baseAgent.
  The end-to-end harness checks every view's heading, the Manuscripts links, deep links and the theme toggle, and runs
  axe on all six views in both themes.

### Changed
- **Toolchain pins (`toolchain.lock`, `pyproject.toml`)**: SSH-signed `agentteams v1.8.0` (`89fcbb52214d`); the
  `proofs` extra pins the signed `mathAgents v1.5.0` release (`75dec76e4360`); `researchteam` stays at `v1.8.0`.
- **Lean gates CI (`.github/workflows/lean-gates.yml`)**: the workflow no longer restores a shared `actions/cache`,
  so every run builds from the pinned toolchain.

## [1.4.2] - 2026-12-30

Patch release of baseAgent (`1.4.2`) on the `1.4` line, adding POLA-partitioned multi-agent planning
benchmarks (Baum's 4-Stack Colored Blocks World and Capability-Partitioned Towers of Hanoi), adopting
upstream `agentteams v1.7.11+` `message_bus` governance and `auto_governance.Verdict`, and updating
toolchain pins to `agentteams v1.7.13` and `researchteam v1.8.0`.

### Added
- **POLA-partitioned planning benchmarks (`models/blocks_world.py`, `models/hanoi.py`)**:
  - Baum's 4-Stack Colored Blocks World on `baseagent`'s POLA core (`BlocksWorldReadView`, attenuated and
    revocable `BlocksWorldMoveCap`, `NativeBlocksWorldSolver`).
  - Capability-Partitioned Random-Start Towers of Hanoi (`HanoiReadView`, disk-partitioned `HanoiDiskCap`,
    exact `O(n)` `NativeHanoiSolver`).
- **Multi-agent team harness (`experiments/hayek_teams/`, `tests/test_hayek_teams.py`)**:
  - 7-arm evaluation runner (`native-rule`, `solo`, `flat-team`, `hier-team`, `hayek-auction`,
    `agentteams-auto`, `agentteams-auto-double-audit`) adopting upstream `agentteams.message_bus`
    (`TopologyPolicy`, `BusLimits`, `BusLimitError`, `TickBarrier`, `drain_inbox()`, `frame_untrusted()`,
    `export_messages()`) and `agentteams.auto_governance.Verdict`.
  - Fail-closed confused-deputy validation in `orchestrator_only_writes` mode, structured halt/truncation
    accounting, and SHA-256-verified frozen team specs (`blocks_world_n5`, `hanoi_n3`, `hanoi_n4`).
- **Toolchain pins (`toolchain.lock`)**: bumped to SSH-signed `agentteams v1.7.13` (`d529e60296d8`) and
  `researchteam v1.8.0` (`0cef50bfce29`).

## [1.4.1] - 2026-12-15

Patch release of baseAgent (`1.4.1`) on the `1.4` line, consolidating post-`1.4.0` API Explorer and
documentation improvements, the C-port trace fix, Experiment 1 bibliography parity, Experiment 2
server-mode hardening, the `agentteams v1.5.3` security pin update, and the Phase 1 hourly GitHub
watcher.

### Added
- **Hourly GitHub watcher, Phase 1** (#13): portable `mkdir` lock with stale-PID recovery, watermarks,
  zero-token fast path, numeric-ID collaborator allowlist, kill switch (`STOP` + decisions-log `HALT`),
  deterministic `fleet-agent` App executor, draft-only outbox with operator `SEND` confirmation,
  bounded `z-ai/glm-5.3` dev/remediation recipe, and shipped-as-files-only `launchd`/`systemd` units
  (`scripts/watcher/`).
- **API Explorer `Manuscripts` tab & top-of-`README.md` quick links**: integrated multi-manuscript reader
  tab (`#/manuscripts`) with two-round UX, WCAG 2.2 AA, and code-hygiene audit revisions, plus a
  Material-style sun/moon theme toggle button (`docs_src/explorer/`).
- **Experiment 2 server-mode launcher & cross-plan join** (#5, #6, #9, #11): `EXP2_HOST=server` support in
  `scripts/operator/run-exp2-confirmatory.sh`, `/proc`-based Linux process inspection (removing `procps`
  / `CVE-2023-4016`), `experiments/exp2/join_confirmatory.py`, and recorded `@security PASS` handover.

### Changed
- **Upstream toolchain pin** (#10): upgraded verified signed pin to `agentteams v1.5.3` (`d616ea9e`) for
  `GHSA-f5r8-788f-39f9` and `GHSA-c747-wgxg-pgcw`.
- **Public `README.md` & `STABILITY.md`**: audited public-facing description and aligned stability policy
  for the public `jlcatonjr/baseAgent` repository.
- **Public CI & hygiene** (#4, #8): ignored `Projects-private/` and correspondence patterns in `.gitignore`
  and exposure gate; skipped tests whose private inputs are absent from the public repository.
- `baseagent.__version__` is `1.4.1`.

### Fixed
- **C port (`ports/c/axtell_firms.c`)**: recorded `mean_firm_size` each period in the trace series so all
  30 model × language cells match across Python, C, C++, Rust, Julia, and Endo.js.
- **Experiment 1 bibliography parity** (#1, #2): synchronized `references.bib` (46/46 parity with
  `references.json`) and enforced fail-closed parity in `AssetCompiler`.

## [1.4.0] - 2026-12-10

Public release of baseAgent (`1.4.0`), aligned with Waterfall Stage 3/3 (`agentteams v1.4.5`,
`researchteam v1.4.2`, `mathAgents v1.4.0`) and featuring integrated multi-manuscript publishing
within the API and documentation application.

### Added
- **Multi-manuscript API & documentation registry** (#647): extensible manifest (`docs_src/manuscripts/manifest.json`),
  top-level `Manuscripts` section (`docs_src/manuscripts/index.md`), `manuscripts` registry exposed in
  `docs_src/explorer/api.json`, and staged Experiment 1 interactive reader bundle (`exp1-stateless-ai-traders`:
  HTML reader, PDF, LaTeX source, figures, and tables) with drift/integrity tests in `tests/test_api_site.py`.
- **Experiment 1 manuscript wave-2 updates** (#646): canonical bibliography updates, S060 wording alignment,
  reviewer edits, and interactive sidebar hover fix.
- **Personal-exchange `.gitignore` protections**: explicit ignore rules below the managed marker in `.gitignore`
  for `workSummaries/`, collaborator letters/replies/messages, internal reports, and transient editor lock files.

### Changed
- **Upstream toolchain pins (Waterfall Stage 3/3, #647):** upgraded and verified signed pins for
  `agentteams v1.4.5` (`5c2d1ac7e18b`), `researchteam v1.4.2` (`a55767b13c70`), and `mathAgents v1.4.0`
  (`9b568375f0f1`), with pin evidence in `references/pin-evidence/2026-12-10-waterfall-v140-pins.md`.
- `baseagent.__version__` is `1.4.0`.

## [1.3.0] - 2026-12-06

Everything below landed after v1.2.0 and shipped in v1.3.0. Experiment 2's production machinery is complete in
code; its paid runs are gated by approvals on `main`, never by the release itself.

### Added
- **Experiment 2's paid pilot controls** (`experiments/exp2/_paid_pilot.py`, #442): one approval gate, a fixed ledger
  per item, the armed transport, the served-model check, stop causes and resume, shared by the reasoning pilot (X22)
  and the comprehension battery.
- **The comprehension battery's paid runner** (X10, `experiments/exp2/comprehension_pilot.py`, #442, #452): `--setting`,
  `--n`, `--seam`; the dry run reads no key; the plan hash covers the runner's gate code (`gate_sources()`), so a code
  or configuration change voids an approval. The battery extensions (E2-11, #506): the reworded legal question
  (`legal_menu`), `--kind`, and the battery-only `default` setting (refused for every cell).
- **The planning pilot's gate** (X15, #443, #448, #467): `identity.require_pilot_exp2` re-verifies on every client
  build; `PilotGate` reserves every attempt in X15's fixed ledger and checks who served it; seeds outside the planned
  blocks are refused; the summary is written to a file; X18's reasoning-off contract is checked twice and a breach stops
  the pilot, with a resume of a breaching journal refused. Its ceiling (`PILOT_CAP_CEILING_USD`) is $380 (X25 as amended,
  #490, #512).
- **The confirmatory runner** (E2-12, #481): `Projects/AgenticCapital/experiment2/sim/exp2_confirmatory.py`
  (`--blocks 1-N [--live]`; the dry run prints `shape_sha256` and `plan_sha256` and reads no key); `confirmatory_plan`,
  `confirmatory_run` and `ConfirmatoryGate` in the driver; `identity.require_confirmatory_exp2` and
  `identity.security_row_verdict` (the approval must name the plan's sha256 and an `@security` row on `origin/main`,
  with no HALT on EXP2).
- **Per-cell reasoning settings and families** (E2-5, #481, #489): a `settings` table in the Experiment 2 config, every
  cell with a `setting` and a `family`, and four reasoning-on cells at `medium` (the registered secondary family,
  X16 and X23).
- **Concurrent runs** (E2-13, #496, #499): `run_blocks`, `workers` and `blocks_in_flight` (`exp2_pilot.py --workers`,
  `--blocks-in-flight`); `llm.concurrency` and `llm.retry_backoff`; the PI's stop rule (X19 as amended): a breach stops
  only its run and drains, and the full stops are a second breach, the drain limit, a provider change, a cost above its
  reservation, a fault and the cap; a stopped runner resumes only with the approval's `resume_after_stop`;
  `comparison_blocks` per pair of families.
- **Resumes, the bound and parallel sets** (E2-14, #508, #520): a run stopped by the provider is resumed from its
  journal, never rerun, up to three times, after pauses of 120, 600 and 1800 s (`llm.resume.pauses_s`);
  `max_blocks_in_flight` is 12; the planning pilot runs as two interleaved sets with one budget (`exp2_pilot.py --sets`; X29, adopted: in the
  planning pilot a breach stops the set it happened in, and any other full stop stops both sets).
- **The throughput probe** (X27 as built to X32, #514, #519): `experiments/exp2/throughput_probe.py` and a probe scope in
  the driver (`identity.require_probe_exp2`); five levels of whole blocks, each held 20 minutes, a failing level retested
  once, any resume unclean; a try's hold is measured to its first stop, with the drain reported separately; its ceiling
  is $570 (the dry run's $517.02 worst case + 10%).
- **The card screen** (X9, `experiments/exp2/card_screen.py`, #505): report-only; each frozen card on a fixed synthetic
  panel, keyed to `template_sha256`; refuses `--live` before the battery freeze; its own ledger and a $0.50 ceiling.
- **`baseagent/production/spend.py`** (internal, #481, #496): the single source of paid runs' spend arithmetic (one
  call's worst case, committed and settled cost) and the append-only, locked run ledger (`RunLedger`), with one-shot
  permits bound to their reservation. `experiments/harness/k2_preflight.py` and `_live_spend.py` import from it.
- **`llm_runner.armed_transport` and `client_for(permit=)`** (internal, #481): with a permit, the real transport refuses
  any call without a reservation.
- **The pinned-run operator script** (`scripts/operator/run-exp2-pinned.sh`, #518, #523): runs an approved probe
  (X27), planning pilot (X15) or battery plan (X10) from a detached checkout of exactly the approved commit, after
  checking that the approval is byte-identical to `main`'s and that the dry run there prints the approved
  `plan_sha256`; for a battery plan it enforces the PI's first-reply token limit when the approval sets one.
- **The operator's pause** (E2-15; held for merge until the four approved runs finish): a `PAUSE` file in a paid run's
  journals folder holds the planning pilot or the confirmatory runner so that the network can be changed with no call
  in flight (`OperatorPause` in the driver, shared by every gate of an invocation). While it exists no block opens, no
  queued run starts, and every run waits before its next attempt with no reservation; the calls already out finish.
  A full stop still wakes the waiting runs at once. The gate counts the calls in flight, from the attempt's admission
  to its journaled receipt, and writes `PAUSE.status`. A pause only delays calls: it adds no failed attempt, resume or
  provider stop. Each pause is recorded with its wall times in the summary (`pauses`) and as `{"j": "pause"}` lines in
  the journal of each run that waited, which `journal_state`, resume and replay ignore. `STOPPING_RULES` gains
  `operator_pause`, and the confirmatory plan's shape records `pause`. That changes `shape_sha256`, and the driver's
  change moves every plan hash. `llm.pause.exclude_from_drain_deadline` (default false, which keeps the current
  behaviour; the config file is unchanged) stops paused time from counting against the drain's deadline once the PI
  rules. A pause is only for an operator-side network or infrastructure change, never a response to replies,
  outcomes, breaches, retry rates or provider errors. Each pause names its reason (`network-change`, `infrastructure`
  or `operator-other`; the runner records `unknown` when `PAUSE` gives none and still pauses). Every pause, resume and
  stop during a pause is appended as it happens, flushed and synced, to `pauses.jsonl` in the journals folder. A
  provider-stop resume whose pause (`llm.resume.pauses_s`) an operator pause overlaps resumes after at least its
  pause: "each after its pause" means after at least that pause. `PAUSE.status` also names the pinned model's slug and
  its snapshot's sha256. The operator scripts are:
  - `scripts/operator/exp2-pause.sh <journals> <reason>`: creates `PAUSE` with the reason and waits for "quiescent:
    safe to change networks". A status counts only if it was written after `PAUSE` was made.
  - `scripts/operator/exp2-resume.sh <journals>`: takes the slug from the run's `PAUSE.status` and runs this checkout's
    `check_snapshot_drift.py --pinned <slug>` (one unauthenticated GET), retrying until the check runs. It removes
    `PAUSE` only when the pinned endpoint has no blocking drift. Drift is refused ("resume needs the PI's word") unless
    `RESUME_ACCEPT_DRIFT=1`, which means the PI has ruled, is printed loudly, and is recorded in `PAUSE` and with the
    resume.

  Both accept only a planning-pilot or confirmatory run's own journals folder under the repository's main checkout,
  with the main checkout found from git's common directory and the folder resolved with `pwd -P`; they refuse a
  symlinked folder.

### Changed
- `baseagent.__version__` is `1.3.0.dev0` on `main`, after v1.2.0.
- `llm_runner.require_verified` refuses an Experiment 2 production client outside the planning pilot's, the probe's or
  the confirmatory runner's scope, and the driver's `Run` refuses a production client without a ledger gate, on a first
  run and on a resume.
- The planning pilot prices each cell at its own setting (`pilot_plan(blocks, periods=None, code_sha256=None, sets=1)`; the
  `setting` argument and `exp2_pilot.py --setting` are removed), and counts completeness per family
  (`required_arms(family=)`, `complete_blocks(..., family=)`, X17 as amended). A confirmatory reasoning breach leaves
  its block out of that cell's family and is never rerun (X26).
- `experiments/exp2/_paid_pilot.SETTINGS` is read from the Experiment 2 config, and `gate_sources()` covers `spend.py`
  and the config, so earlier X10, X22 and X15 plan hashes no longer match (a rerun needs a new approval).
- The Experiment 2 config requires both the PI and the operator as approvers (X24), and an approval counts only on
  `origin/main` (`signature_keys` is empty).
- The decider can back off before a retry, only when `llm.retry_backoff` is configured, so Experiment 1 is unchanged.
- CI: pytest's `timeout-minutes` is 60 (#491); the tests also run on `release/1.3` (#487).
- **The operator's pause follows the PI's rulings** (E2-15; Kevin's email of 28 November 2026, D5-04–D5-08). The
  Experiment 2 config gains `llm.pause`: `exclude_from_drain_deadline` true, so paused time doesn't count toward the
  drain's limit, `drift_flag_after_hours` 2 and `pi_word_after_hours` 24. `pause_settings()` validates
  both (positive hours, the drift flag below the PI's word, no unknown key) and keeps the conservative defaults when a
  key is absent (paused time counts; 2 h; 24 h). `operator-other` is no longer a reason: a pause is only for
  `network-change` or `infrastructure`. A pause longer than the drift flag records `drift_flag: true` with its
  length in `pauses.jsonl` and the summary's interval, and each run that waited across it gets `drift_flag` and
  `pause_s` on its journal's resume line, for the drift analysis on actual send times with its split-block sensitivity
  check. `PAUSE.status` reports the run's two thresholds, and `exp2-resume.sh` refuses to lift a pause longer
  than the run's `pi_word_after_hours` ("REFUSED: the pause is longer than 24 hours; resume needs the PI's word")
  unless `RESUME_PI_RULED=1`, printed loudly and recorded in `PAUSE` and with the resume. The endpoint check still runs,
  and its refusal stands on its own. The registration draft's §9 registers all five rulings, and
  `STOPPING_RULES['operator_pause']` states them. After the methodology review: the registration defines a block
  split by a pause (calls' `req.wall` on both sides of it; every pause) and records that the drift model's time
  variable is now each call's send time; the drift analysis derives what a pause affected from send times and
  `pauses.jsonl`, the journal mark being a convenience only; every resume record carries `pi_word_needed`, and the
  summaries list `pause_departures` (an unknown reason, or a long pause resumed without the PI's word recorded); the
  confirmatory plan is not ready unless `llm.pause` names all three values; and `exp2-resume.sh` measures the pause
  from the earlier of `PAUSE`'s `t` and the runner's `paused_since`. `exp2-pause.sh` now writes `PAUSE` whole, to a
  temporary file in the same folder linked onto `PAUSE` in one step, and the runner takes the reason only from a
  complete read: an empty or unparseable `PAUSE` is read again on the next poll and becomes `unknown` only once it
  has stayed unchanged for two polls, or the pause ends first (a read between creation and write had recorded a false
  `unknown` departure in CI). The pause itself still holds the moment `PAUSE` appears. The config change moves the planning pilot's and the confirmatory
  plan's hashes. The X10 battery (P-bc, P-d, P-a) was complete before it.
- **The battery freeze** (E2-4, EP5; the operator's decisions of 28 November 2026). The Experiment 2 config's
  `pending_decisions` is empty: X18 (reasoning off for the confirmatory cells) and X10 (the card frozen as it is, the
  comprehension battery complete) are recorded. It fills `script.pins` (the twelve cells' `template_sha256`, four
  distinct cards; tools off, draws aligned), `script.python` 3.12.7, the caps per run (`none` $1.10, `medium` $7.50,
  `spend_cap_usd_per_run` $7.50; worst-case runs $1.01 and $7.06), the confirmatory level (48 workers with 3 blocks in
  flight, lowered from the throughput probe's clean 48 with 12 so that the worst-case drain, 44.8 h, stays within the
  48-hour limit; a departure from X27, recorded in the registration's §12 pending the PI's written approval) and the
  per-call bounds (`none` 15.031 s, `medium` 35.829 s, the probe's worst observed at plan
  `0d2082c1`, provisional until the planning pilot re-derives them). `signature_keys` stays empty, so the approval is
  valid only on `origin/main`. `draft` stays true until the counts (E2-6). The confirmatory dry run is now ready. A
  new test refuses an approval missing the PI or the operator (X24). The driver's X29 docstrings say X29 is adopted
  (text only). The registration draft records the pins, level, bounds and caps, and lists the permutation test's seed
  integer as open. After the methodology review: the registration poses the X23 calendar's level to the PI before the
  planning pilot (proposed: the runs' 48 with 3), proposes the calendar's method (simulating the runs' schedule from
  the pilot's per-run times) and order, and a rule for B if the re-derived bound breaks the drain limit (a new test
  shows such a plan is refused); it reports the comprehension battery's extension runs (P-a, P-d, P-bc) and the old
  legal question's misses by side, as a result. The config change moves the planning pilot's and the confirmatory
  plan's hashes.

### Fixed
- The battery fsyncs each pool row before it counts (#478), and redacts key fragments from captured text (#494).
- The Experiment 2 driver binds each LLM run's seed to its sealed backend before the first call, on a fresh run and on
  a resume. Without the bind, the profile's seed policy refused every call before it was sent: the X27 throughput probe
  of 27 Nov 2026 (plan `c0a1d457`) sent nothing, and the planning pilot and the confirmatory runs would have failed the
  same way. The new `tests/test_exp2_sealed_path.py` runs the driver through the real sealed backend, with a scripted
  transport and no key.

### Security
- Experiment 1's signed-approval route (`require_paid_v02`) accepts a verify key only if it is in an authorized
  verify-keys directory and byte-identical to its copy on `origin/main`, read with replace objects off (#484). Before, a
  self-minted key could sign.

### Removed
- `ac_sim_exp2.paid_client_for` and `ac_sim_exp2.REASONING_OFF_SETTING`.

### Documentation
- `STABILITY.md` lists Experiment 2's remaining gates in `baseagent.production.identity` (`require_pilot_exp2`,
  `require_probe_exp2`, `require_confirmatory_exp2`, `security_row_verdict`) as experimental, beside
  `require_paid_exp2` (the operator, 26 November 2026), and states that `baseagent.production.llm_runner`,
  `failure_labels`, `script_custody`, `script_controls` and `spend` are internal to the production runners, and that
  `baseagent.script_mode` (`ScriptModeMixin`, `script_options_from`) is an internal helper of the built-in seams (the
  operator, 25 November 2026). Nothing changes in code.
- A complete, current API reference for 1.3.0 (#513).
- The script-harness guide no longer recommends `ScriptModeMixin` to seam authors; it points to `augment.script`'s
  `check_style`, `configure_agent` and `ask_card`. It documents the CLI's `--module`, `--out`, `--golden` and
  `--write` options and the card pins (`pin_for`, `require_pin`, `require_pins`, `TemplatePin`,
  `extra_text_hashes`), and replaces its link to a repository-only note with on-site text.
- The production layer's docstrings, `STABILITY.md` and the API reference describe it as serving Experiment 1 and
  Experiment 2; one-line docstrings were added to public members that had none (docstring-only).
- The public changelog now leaves out every path in the repository's references folder, not only the handoffs (a
  test guards it).

### Known limitations
<!-- The rc.1 bump PR updates this list to the state at the cut. -->
- 1.3.0 alone runs no Experiment 2 pilot or confirmatory block: each paid run needs its own approval on `main`, with
  the PI's D26, the operator's go and an `@security` row naming its plan. The confirmatory runs also need the frozen
  configuration (`draft: false`, the counts, the per-setting caps, the harness block) and `EXP2-APPROVED.json`, minted
  after the release by the PI and the operator.
- The harness backend exposes no `Retry-After`, so a 429 waits for the configured backoff.

## [1.2.0] - 2026-11-20

Tagged `v1.2.0` on `release/1.2` (tag object `04fb8a9c`, peeled `34934736`), signed by the operator with the release
key. The first 1.2 release, on `release/1.2`, cut from `main` at `59c63f19` (after the 1.2 pin PR #432 and the CI triggers
PR #433). It follows the release candidate `v1.2.0-rc.1` (tag object `4daa4c87`, peeled `78786f7b`, 20 November 2026)
with no change to code or pins: only the version, this section and the install documentation move. It pins the 1.2
toolchain lines: researchteam v1.2.0, agentteams v1.2.1 and mathAgents v1.2.0, each under its operator-signed
release-line row, and agenticStats v0.2.0-beta.1 in the optional `stats` extra. 1.2 carries no breaking change, and the
breaks announced for 2.0 stay announced for 2.0 (`STABILITY.md`). No Experiment 1 pin moves with this release.

### Added
- **The battery's model-substrate WASM switch** (`experiments/battery/wasm_switch.mjs`; operator decisions of
  2026-11-19). One resolver serves `paid_cell.mjs`, `paid_schelling.mjs` and `launch_wave.mjs`:
  - **The switch.** `--wasm on|off`, a wave manifest's `"wasm": "on" | "off" | "mixed"` with
    `"wasm_unenforced_ack"`, and `BA_WASM`.
  - **The projected floor.** agentteams' `.agentteams/sandbox-state.json` is read with no-follow and a 4 KiB cap,
    then checked by hand (`validateProjection`, mirroring agentteams' `validate_record`) for exactly the key set of
    agentteams' schema. The schema is vendored (`sandbox-state.schema.json`) and the tests pin its digest and compare
    its key set with the reader's. A git-tracked floor marker makes a deleted projection refuse; it is committed in the
    same PR that turns the brief's floor on.
  - **Under `on`.** A language-only key runs as `<lang>-wasm-cmd` on wasmtime. A native key, `--runner node`, or a
    language without a wasm-cmd build refuses. In-guest and actuator arms run only with `--wasm-unenforced`, stamped.
  - **Mixed waves.** Native arms run under a projected `on` only when the manifest declares `"mixed"`.
  - **Lowering the floor is not yet available.** `BA_WASM=off` and a manifest `"off"` never lower a projected `on`.
    `--wasm off` against it also refuses (`wasm-relaxation-unavailable`): it will need a one-shot operator-signed
    decision, which isn't implemented yet. `scripts/verify_wasm_relaxation.py` (agentteams' gate) is kept, unused,
    for that work.
  - **Committed mixed manifests.** A `"mixed"` manifest forwarded with `--wasm-manifest` must lie inside the
    repository, be git-tracked (a literal pathspec, never a glob) and have no uncommitted change.
  - **No local paths in records.** Refusal rows carry a fixed reason code; a cell's run error is sanitized (repository
    root `.`, home `~`). `launch_wave`'s run manifest records paths repo-relative (`<out-root>/…` or `<outside-repo>`
    otherwise) in `argv`, `out_root`, `pools[].out` and `pools[].live_argv`, and gate details carry fixed reasons. The
    details go to stderr. `launch_wave`'s S3 check of committed inputs also uses literal pathspecs.
  - **Rows.** New fields are appended after every existing field: `wasm_sandbox`, `wasm_sandbox_source`,
    `wasm_enforced`, `wasm_runner`, `os_sandbox` (`"unverified"`), and `wasm_unenforced_ack` when used.
  - **Default.** Unset is today's behaviour. `brief.json` doesn't set the floor yet.
- **Experiment 2 identity and card pins** (experimental; plan P02). Additive; Experiment 1's checks are unchanged:
  - **Identity.** `identity.EXP2_SCHEMA` (`exp2-code-identity/0.1`), stamped by `compose_v02(..., schema=...)`. The
    import closure already covers the script harness, so a change to any harness file changes the identity.
  - **Card pins.** `augment.script.pins`: a per-arm pin record `{seam, tools, extras, draws, template_sha256}`.
    `require_pins` recomputes each pin from the seam modules now and refuses a card template that differs. `draws` is
    a run parameter recorded in the pin, not hashed into the template.
  - **Extras' text is pinned.** A requested extra block's extractor source and declared `wording` enter
    `template_sha256`, not only its name. Templates without extras hash exactly as before.
  - **The paid gate.** `identity.require_paid_exp2`, reached from `llm_runner.require_verified` (internal, not a
    public name), refuses a draft
    configuration, open `pending_decisions`, a pin mismatch, another Python or renderer version, a missing spend cap,
    an Experiment 1 identity or approval, and an approval that does not bind `APPROVAL_FIELDS_EXP2` (the 0.2 fields plus
    the card pins, the Python and renderer versions and `spend_cap_usd_per_run`). `require_approval` gains keyword-only
    `fields` and `extra_want`; its defaults keep today's check.
  - **Configuration skeleton.** `Projects/AgenticCapital/experiment2/config/experiment2_v0.json`: a draft with neutral
    placeholders and the open registration decisions listed; approvers named by role (the science owner, the
    co-investigator and the operator). No approval artifact is created.
- **The Experiment 2 card family** (experimental, offline; #405, #408). Defaults leave every run unchanged:
  - **Seams.** `cda.zi.choose` and `cda.zi.code`, the neutral-wording `cda.zi.neutral.*` and the descending-menu
    `cda.zi.reversed.*` (`baseagent/markets/script_seams.py`), with a `market_rules` extra block. The earlier "hole"
    wording is retired.
  - **Market model.** `CDAMarketModel(llm_seam=, menu_order=)` selects a seam of the CDA family and the menu order;
    the defaults (`cda.zi`, ascending) are today's behaviour.
  - **Offline tools** (`experiments/exp2/`): the draws probe (with its evidence), the comprehension battery, the
    index-misread counter, the gated reasoning-pilot runner and stub models.
- **`check_snapshot_drift.py --pinned`** (#416): drift on endpoints a run never calls is reported as advisory; the
  default is unchanged. The reasoning pilot resumes without repeating calls.
- **The Experiment 2 production driver** (experimental, plan P03; #424).
  `Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py` runs script traders under the production layer (custody,
  a journal entry before each call, budget, gate, replay and resume), with the eight cells, the X20 controls and blocks.
  - `baseagent/production/script_custody.py` (the sealed per-trader decision seam) and `script_controls.py` (the
    offline control backends), both internal.
  - `augment.script.RunHalt` and `decide_via_seam`. `ScriptCDATrader` uses a granted seam and never falls back;
    `SCRIPT_ENTRY` also guards the spend cap and the endowment.
  - `llm_runner.for_run` gives endowment custody for `CUSTODY = 'script-endowment'`.
  - `experiment2_v0.json` gains its run keys and stays a draft, so the paid gate refuses it.
- **A drift test for the wasmtime grant** (`tests/test_wasm_grant_parity.py`). agentteams owns the grant spec, which
  was seeded from `experiments/battery/wasmtime_cmd_runner.mjs`. baseAgent now vendors its `--print-spec` output and
  its 114-case accept/refuse corpus (`experiments/battery/wasm_grant_{spec,corpus}.json`, from agentteams `ad06059e`)
  and pins both digests. The test checks that the runner's flags, defaults and bounds equal the spec and that
  `assertGrantFlags` gives every corpus verdict. When an installed agentteams ships a different spec, the test skips
  with a review notice. No runtime change; the argv-tail difference from agentteams is documented in the test.
- A `stats` extra pinned to agenticStats `v0.2.0-beta.1` (peeled `7a4dc22c`; a pre-release, pinned under its own
  `@security` clearance; private, over SSH), with an S-10 constraints file
  (`Projects/AgenticCapital/Statistics/stats-constraints.txt`), an access guide (`docs/operator/agenticstats-access.md`)
  and a guide for John and Kevin (`Projects/AgenticCapital/Statistics/AGENTICSTATS.md`). It isn't in the base install
  or in CI. agenticStats is a first-party toolchain-group member since group sequence 3.
- **The agent script harness** (experimental; `augment.script`, contract `docs/specs/script-card.spec.md`). An
  LLM-augmented agent in script mode is handed the script its plain twin runs, the script's inputs and its expected
  output. The code blocks and inputs are extracted from the model at decision time; the wording around them (header,
  notes, instruction, tool sentences) is declared once per seam and pinned by `template_sha256`:
  - **Cards.** Each card holds the rule's source (by `ast`, under declared transformations that are asserted), the
    payoff code where defined, the inputs, the legal set and a strict reply contract. Each card has template and
    card hashes and a manifest.
  - **Unusable replies.** An unusable reply is no decision; nothing is substituted.
  - **The RNG tool.** The optional tool is the agent's own `rng`, accepted only with the rule's own arguments, once
    per decision. Draws are live by default; `aligned` is optional.
  - **Seams:** `cda.zi` (the Experiment 2 core; it renders the October 2026 battery's golden prompts exactly, except one line: the payoff
    note, corrected because the trade price is the standing order's),
    `zi.quote`, `schelling.relocate`, `sugarscape.rule_m` and `axtell.firm`.
  - **Models.** Opt in with `llm_prompt="script"` and `llm_script={...}` on `ZIMarketModel`, `CDAMarketModel`
    (`ScriptCDATrader`), `SchellingModel`, `SugarscapeModel` and `AxtellModel`. Prose stays the default.
  - **CLI.** `python -m augment.script list|render|manifest|check|docs`, with goldens in `tests/golden/script_cards/`.
  - **Docs that import from the code.** The guide `docs_src/guides/script-harness.md` includes a golden card, a seam
    reference generated from the seam declarations and rule functions (`docs --check` is tested), and a usage example
    the tests run. The contract is rendered as the page `reference/script-card-spec.md`.
  - **Agent support.** The skill `.claude/skills/script-harness/` and the read-only agent `@harness-architect`
    (rostered on 2026-11-17).
- **Script-card assurance** (`augment.script`). Each guarantee below is enforced at every render unless marked as a test:
  - **The running code.** A card's code is read once from its file and must compile to the running code object
    (`StaleSourceError`).
  - **Self-contained.** The function has no defaults, closures, off-card helpers or shadowed builtins.
  - **Only the declared transformations.** The card differs from the source by nothing else (a round-trip check).
  - **The function the agent's plain path calls.** Each plain class declares its rule as a class attribute
    (`QUOTE_RULE`, `RELOCATION_RULE`, `MOVE_RULE`, `TIE_RULE`, `TIE_SET`), and the card checks that binding
    (`BindingError`). The payoffs are bound the same way.
  - **The agent decides from its card.** `SCRIPT_ENTRY` and `check_entry` refuse a subclass that overrides the step,
    an input method or `prompt_style`.
  - **Exact inputs.** Non-integers are refused, never rounded. The plain and LLM paths share one input method
    (`quote_inputs`, `relocation_inputs`, `firm_alternatives`).
  - **No silent treatments.** Information treatments are refused in `cda.zi` script mode.
  - **Runtime verifier (tests).** `augment.script.verify` and `tests/test_script_binding.py` check, decision by
    decision, that the plain rule's arguments equal each card's inputs and that each backend request is the card. About
    25 deliberate-break tests cover the checks.
- `augment.llm_choice`:
  - `request_value(..., on_unusable=NO_QUOTE)` (template fix 1.1; the prose `LLMTrader` reaches it through the opt-in
    `llm_on_unusable` below; script mode never substitutes);
  - `tally_outcomes` (counts `none` as well);
  - `strict_int` (the public name of the strict parser).

  Every model counts `no_decisions`.
- **No-substitution for the prose `LLMTrader`** (experimental, additive; template fix 1.1, second half). The keyword
  `llm_on_unusable="default"|"no_quote"` on `ZIMarketModel` and `CDAMarketModel` (default `"default"`, unchanged;
  a flip is a 2.0 candidate only). Under `"no_quote"`:
  - an unusable reply posts nothing and draws nothing from the trader's stream. It is recorded as
    `decided_by="none"`, with the reason. This covers `LLMTrader` and `InformedLLMTrader`, through the new slot
    `LLMTrader.on_unusable`.
  - each prose LLM trader is checked fail-closed (`check_no_quote_entry`, the `check_entry` pattern). Every method on
    the no-quote path (`step`, `_choose_price`) must be listed in the `NO_QUOTE_ENTRY` of the class that defines it.
    A subclass that overrides one undeclared is refused (TypeError); Experiment 1's trader overrides `step`.
  - valid replies give the same prices as the default mode, but after the first unusable reply the two modes' trader
    streams diverge, so runs in the two modes are not common-random-number paired from there.

  `no_decision_rate()` sits beside `fallback_rate()` on both models. Known, left for a recorder fix: the v15
  recorder (`kevin_cda` only) labels every LLM decline `opp … who="rule"`. Under `llm_on_unusable="no_quote"`, declines can trigger the default quiet stop, so period length depends on the LLM failure rate; report stop and ticks alongside efficiency.
- **ZI market period rules and LLM membership stream** (experimental, additive; defaults unchanged, both 2.0
  candidates only). Both are keywords on `ZIMarketModel` and `CDAMarketModel`:
  - `period_rules=None|"booked"` (`CDAMarketModel`: `institution="harness"` only). Under the default rules the quiet
    stop also needs an empty book, so it fires only when no active trader posts a quote, and periods otherwise run to `max_ticks`.
    A fill is booked only on its owner's next step, so a fill made after that step in a period ended by `max_ticks`
    is lost; for example, seed 0 with a 3-tick period books surplus 684 of 700. `"booked"` stops after `quiescence`
    tradeless ticks whatever the book, then books every outstanding fill and counts it in `late_bookings`. The CDA
    harness books through `strategies.settle`, so a `CDATrader` is booked too. Exploratory, 5 seeds × 25 periods,
    not paired across rules: the quiet stop, not the booking, shortens periods (mean 17.0 ticks vs 200); efficiency
    is not compared.
  - `llm_membership="main"|"substream"`. `"substream"` draws a fractional `llm_agents` membership from each trader's
    `("llm", aid)` substream rather than the model stream, so the share no longer shifts the activation order.
    Membership is nested across shares for one seed.

  `CDAMarketModel.metadata()` (and so each trace) records `period_rules`, `llm_membership`, `llm_on_unusable`,
  `quiescence`, `max_ticks`, `turns` and `stop_codes`, and each trace frame carries its period's `stop` (as a
  `stop_codes` number, since frame scalars are numeric), `ticks` and `late_bookings`, even at the defaults.
  Under `llm_on_unusable="no_quote"`, declines can trigger the default quiet stop, so period length depends on the LLM failure rate; report stop and ticks alongside efficiency.
  `ZIMarketModel` gains them as attributes, with `late_bookings`. Documented, not changed: the `zi.quote` card's
  payoff note (`_settle` runs if the quote trades) does not hold for a fill at the `max_ticks` boundary under the
  default rules. Changing the note would move the card goldens, so it waits for a card-version change. The ports,
  the Wasm demo host and `wasm_cda_draw_parity.py` implement the default rules only (`ports/README.md`).
  Also fixed: a stale comment on `rng_substream` keying.
- `python -m baseagent.analytics.defaults list|sync|release-files` and the catalogue
  `baseagent/analytics/catalogs/default-results.json`: the analytics app's default results (Experiment 1: the final v22
  control record and five T51 models), imported straight from the repository into a `defaults` results root, only
  while a verified release covers every file read (#342). Adapters gain `exp1.read_controls`, `exp1_t51.read_t51` and
  `_gate.NotReleased`.
- `defaults sync --dry-run`: checks every catalogue entry without importing and lists unknown keys as masked key paths
  with file counts, instead of stopping at the first (all of them for T51 entries, whose key checks now all run before
  any value check). Exits 1 unless every entry is clean.
- Imported Experiment 1 experiments record `source.importer`: the package version, `closure_sha256` (the importer's
  module closure and the measure dictionary) and `format_sha256` (the files that decide the mapping). `defaults sync`
  and `list` report an entry whose `format_sha256` has changed, and `sync --reimport ID` imports it anew. The earlier
  experiments are kept and the new ones' `supersedes` names them, as a changed source now does too.
- A second synthetic T51 fixture, `exp1-shapes/t51/synthetic-model-v11`, in the result writer's full shape.
- **X-E1, the Experiment 1 identity check** (`experiments/exp2/check_exp1_identity_unchanged.py`; operator tool, not a
  CI job). For configurations v20 (0.2.7) and v22 (0.2.9) it installs the pinned wheel offline with
  `--require-hashes` into a throwaway venv on the declared Python, imports the `exp1-v1.0` anchor's driver from a
  scratch clone (no results checked out), and asserts that the composed identity equals each approval's
  `simulation_code`. A missing wheel or interpreter is reported as unverified and exits 2; a mismatch exits 1. It also
  reports, for information, that the current checkout's Experiment 1 identity differs. Every Experiment 2 PR runs it
  locally and attaches its log. Its logic is tested without the wheels (`tests/test_exp2_check_exp1_identity.py`).

### Changed
- **Toolchain: the 1.2 line.** researchteam v1.2.0 (`7da258f6`) and agentteams v1.2.1 (`a7ab95e2`) in `toolchain.lock`,
  and the `proofs` extra at mathAgents v1.2.0 (`bf4716cf`), each under its operator-signed release-line row. The agent
  files are re-rendered by agentteams 1.2.1 in merge mode (no `--overwrite`): 108 sections keep their local text
  (`references/pin-evidence/2026-11-20-render-1.2-frozen-sections.md`). The trust roots adopt agentteams 1.2's new
  text, including its "GitHub management" and "Integration-branch merge authorization" sections; the latter grants
  nothing on its own (no signed authorization file or integration-branch model exists). New, not yet wired:
  `.claude/hooks/work-summary-stop.py`. Deferred to a later release: removing the legacy `tool-pandoc` agent files and
  fully re-rendering 15 Goose recipes that have no fences.
- **CI checks the script-card follower against every port.** The `port` job of `conformance.yml` now runs
  `tests/test_script_smoke.py` Part B (the `cda.zi` card follower against that port's v15 stream hashes) on the binary
  its conformance step just built, in all seven ports. With `SCRIPT_SMOKE_REQUIRE_PORT` set to the job's port, a cell
  that cannot run fails instead of skipping; elsewhere it still skips. The job now installs the hash-locked
  `.github/ci-requirements.txt` from PyPI (new egress for this job, cleared by the security reviewer), and the workflow
  also triggers on changes to `augment/script/**`, `baseagent/script_mode.py` and the two script tests.
- The plain rules of the ZI template, Schelling and Axtell are now named module functions (`quote_price`,
  `relocation_target`, `tied_alternatives`, `choose_among`), called in the same order with the same draws, so a
  script card can show the code that runs. Every trace, parity and placebo test is unchanged. `LLMFirmAgent`'s
  prose fallback now calls these functions instead of a hand copy of the rule.
- `baseagent.__version__` is `1.2.0` (`1.2.0rc1` for the release candidate; `1.2.0.dev0` on `main` after v1.1.0).
- A key the Experiment 1 importer doesn't know is refused with the module that holds the allowlist named
  (`exp1_t51.py` for T51 records; it named `exp1.py` for both).
- The release procedure (`references/releases/README.md`) gains step 4: run `defaults sync --dry-run` before
  announcing a release.
- Toolchain: researchteam v1.1.4 and agentteams v1.1.3 (#352), which also completes the researchteam Layer 2 sync at the
  1.1 pins that 1.1.0's known issues deferred. baseAgent adopts the operator-signed S-10 first-party toolchain group
  (`.agentteams/toolchain-group.json`, sequence 1). Releases of agentteams, researchteam and mathAgents skip the 14-day
  cooldown and the per-release operator row; the vulnerability search, Rule S-9's signed-tag check and the
  latest-stable rule still apply.
- The root `AGENTS.md` is now agentteams' Goose render (#355), replacing the hand-restored `content v=1` bridge. With
  Codex unfrozen (D73) every `--update` and autosync re-renders it, so the F1 restore is retired. Goose now reads the
  same v3 constitutional core as the other surfaces.
- `.claude/CLAUDE.md`: the "Rule S-10: the 14-day cooldown stands" section, deferred in 1.1.0's known issues, is
  replaced by a short section on Rule S-10 and the group; the projection rule's `AGENTS.md` wording is corrected.

### Removed
- The analytics lane guard `test_the_market_model_module_is_unchanged_by_this_lane`
  (`tests/test_analytics_market.py`). It enforced a per-lane rule of a merged metaplan, always skipped in CI's shallow
  checkout, and failed locally on `dev/main` and on any branch that edits `baseagent/markets/`.

### Fixed
- `--events` now finds a final control record's event files in `final/events_final_vN/` (the 1.1.0 known issue; #342).
- The T51 importer accepts the manifest fields the result writer records (`unconstrained` at the top level; `world`,
  `tier` and `unconstrained` under `manifest`), so `defaults sync` imports the five T51 models instead of refusing
  them. `unconstrained` is kept in each run's `source`.
- The T51 importer accepts every model-profile key the experiment config allows (`min_p`, `top_k`, `reasoning` and
  `jev_instruction` were missing), and checks a `reasoning` object's keys against `llm.reasoning_values`. Four of the
  five T51 models were refused on these. `limits` may carry `trader_budget_opt_out`. A `served_by` provider or model
  that the reply didn't name (null in the record) is imported as "(unreported)" instead of refusing the record.

### Security
- **wasmtime crate 48.0.8 → 48.0.9 in the embedded Rust hosts** (`serve/deploy/{component-host,linux-e2e,wt-limits}`;
  wasmtime and its `=48.0.9` internal crates, and cranelift 0.135.8 → 0.135.9). Fixes RUSTSEC-2026-0566 to 0573,
  three of which could let a hostile guest abort the host process. Only the lockfiles change. The two hosts' own
  acceptance checks pass on 48.0.9 (resource limits enforced; real C component with mediation enforced).
- **wasmtime CLI 36.0.16 → 36.0.20** in the conformance workflow's `wasm` job, and for the battery's command and
  in-guest runners. This picks up the 36 LTS line's fixes for GHSA-mghf-wjfp-p5xm and GHSA-897f-g5gm-fmxm (critical
  Cranelift miscompiles) and GHSA-6fr9-xmw9-5352 (untracked host memory in the component model), among others.
  - The S-10 evidence is in `references/pin-evidence/2026-11-19-wasmtime-36.0.20.md`.
  - An A/B re-certification on identical artifacts, with stub backends only, gives the same rows on both engines
    for the deny probes, the cmd-vs-native and in-guest parity cells, and the Layer-4 traps
    (`Projects/LLMWorkflowReliabilityABM/data/recert-wasmtime-36.0.20/`).
  - The CLI isn't part of the package.

### Known issues
- Deferred to a later release (operator ruling, 2026-11-20): removing the legacy `tool-pandoc` agent files, and fully
  re-rendering the 15 Goose recipes that have no `AGENTTEAMS` fences. agentteams 1.2.2 is the next toolchain step.
- Decision D54 (`s10-exemption-release-key-signed-tags`) still overlaps the first-party toolchain group; whether to
  retract it is an open operator decision (`.claude/CLAUDE.md`, Rule S-10).

## [1.1.0] - 2026-11-11

Tagged `v1.1.0` on `release/1.1` (tag object `6ea7cdb2`, peeled `28a09815`), signed by the operator with the release
key. The first release on `release/1.1`, cut from `main` at `653ee67a`. Its number matches the agentteams, researchteam and
mathAgents v1.1.0 releases it pins (Jim, 9 November 2026). It replaces the 2.0.0 label of 6 November (D-4); no 2.0.0
was ever tagged. 1.1.0 carries no breaking change, and the breaks announced for 2.0 stay announced for 2.0
(`STABILITY.md`). Experiment 1 v1.0 is closed and is reproduced from its 0.2.x tags and wheels
(`Projects/AgenticCapital/experiment1/REPRODUCING-v1.0.md`); no Experiment 1 pin moves with this release.

### Changed
- `baseagent.__version__` is `1.1.0`. (It was `2.0.0.dev0` on `main` from 6 to 9 November, when the release was
  labelled 2.0.0 and the breaks announced for 2.0 were moved to 3.0; both are undone, and the deprecation text, docs
  and ports say 2.0 again.)
- **Toolchain pins move to the coordinated 1.1 releases**, each a verified signed tag pinned by its peeled commit:
  agentteams `v1.1.0` (`9b16fb54`) and researchteam `v1.1.0` (#323, `b5e892a9`), then researchteam `v1.1.1`
  (`8f4dfd51`; #326, `3659ae90`) in `toolchain.lock`; the `proofs` extra pins mathAgents `v1.1.0` (`274bceaa`), now
  installed from the public `jlcatonjr/mathAgents` repository, and CI no longer uses a deploy key (#328, `b9b0d959`).
  Jim's Ed25519-signed line-move rows `release-line-agentteams-1.1` and `release-line-researchteam-1.1` record the
  move from the 1.0 line (#334, `35d7ef31`).
- **agentteams projects the project rules itself** (BA-9a; #333, `653ee67a`). `brief.json` names `.claude/CLAUDE.md`
  as `project_rules_source`, and `agentteams --sync-project-rules` writes the copies into
  `.github/copilot-instructions.md` and `.goosehints`, a reference into `AGENTS.override.md`, the pointers in the
  orchestrator and security agent files, and `references/agent-surface-matrix.md`. The interim
  `scripts/sync_project_rules.py` and its hand-made matrix are retired; `tests/test_project_rules_projection.py` checks
  agentteams' blocks. On Copilot the orchestrator's and security's Project-Specific Notes now sit before the first
  generated fence, inside GitHub's 30,000-character agent body limit.
- D68 is resolved: under mathAgents v1.1.0 the nine pipeline agents' M6 pilot text is conditional on `mcp_grants`,
  and baseAgent grants none (VERIFIED row, #334).
- **Codex is unfrozen** (D73). agentteams (v1.0.4 at D73, v1.1.0 from the 1.1.0 lock) renders the team for Codex under
  `write_policy: "orchestrator-only"`.
  A role gate limits every spawned agent to read-only tools, and it holds only through `.codex/confined-run.example.sh`.
  Starting `codex` directly is unsupported. `.codex/hooks.json` now wires agentteams' role gate in place of
  `scripts/codex_confine_hook.py`, as D59 decided. The adopted agents keep their committed Codex files until 1.2.0, and
  mathAgents' pipeline is not operational on Codex. Guide and confinement test: `docs/operator/codex-confined-launch.md`.

### Added
- **Experimental: `augment.backends.tool_chat`**, a tool-use chat backend: one sealed tool call per decision, built on
  the OpenRouter `ChatBackend`, for the AgenticCapital alignment work (`dev/agenticcapital-alignment`). It isn't in
  `augment.__all__` and isn't part of the public surface (`STABILITY.md`). Its only caller is the exploratory
  script-prompt battery, `Projects/AgenticCapital/experiment1/exploratory/script_prompt_battery/`. The battery and
  its records are exploratory, not part of Experiment 1, and outside its identity; its own tests run from that folder,
  not in CI.
- Analytics as a framework feature, version 1 (experimental; report
  `Projects/VisualizationAndTrace/06-analytics-applications-for-baseagent.md` §6, F1–F4 and S3, M1, M4, R1):
  `baseagent.analytics` (declarations with read-only scalar facets, a collector that records when each value was
  measured, run records that keep failed and censored runs, a batch runner for replications, factorial,
  Latin-hypercube and rows designs, confined to create-only writes under its output folder and refusing any
  declaration marked `augmented`); the schemas `baseagent-table/v1`, `baseagent-run/v1`, `baseagent-manifest/v1`, `baseagent-stream/v1` and
  the draft `baseagent-analysis/v1`; the checks `python -m baseagent.checks.stream` and `python -m baseagent.checks.runs`;
  the Schelling spec `models/analytics_specs.py`; and four browser applications in `analytics/` (trace replay with a
  several-seed strip, replications (now "One family"), run accounting, a comparison panel that computes nothing), with a Playwright suite,
  its mutation check, and a no-dependency data check in CI. Guide: `docs_src/guides/analytics.md`.
- Results tracking (experimental): `python -m baseagent.analytics.results` keeps a registry of results folders
  (`roots add|remove|select|list`), runs a design as a named experiment (`record`, writing `baseagent-experiment/v1`
  first and the manifest last), lists a folder's experiments including older batch folders found by discovery
  (`list`), and serves the pages read-only on 127.0.0.1 (`serve`). New pages: Results (pick a folder, an experiment,
  families and runs), One run, and Several families (two or more settings, from one or several experiments, compared
  descriptively with Student-t and Welch intervals). Schema `experiment.schema.json`.
- Analytics v2 (experimental; metaplan `tmp/by-week/2026-W44/analytics-v2/METAPLAN.md`, six lanes in parallel):
  - an Experiment 1 importer (`baseagent.analytics.adapters.exp1`: controls and T51 to experiments with a runs table,
    inline periods, LLM call accounting and recorded checks; gated on a verified release);
  - signed release records (`baseagent-release/v1`, verified against the pinned operator key; `releases` command; an
    operator signing script; a release banner on every page showing released data);
  - analysis v2 (DRAFT) in the comparison panel, with several intervals per comparison, and the `exp1_analysis`
    adapter;
  - phases, exclusions and LLM call accounting in the run accounting and family pages;
  - a CDA market spec and market view, and a measure dictionary for the 39 run measures and 13 period fields, written
    from the specifications;
  - `code.files` / `code.identity` provenance; a Versions page; a conformance adapter and Conformance page;
  - deterministic fixtures, and plugin test scaffolding;
  - the one-family page scales to 44,000-run experiments.

  Schemas: `release`, `measures`, `conformance`; additive fields in `run`, `manifest`, `table`, `experiment`,
  `analysis`. `checks.runs` reads runs tables.
- Analytics navigation (experimental; two UX audit rounds, plan `tmp/by-week/2026-W44/analytics-navigation-ux.plan.md`):
  a shorter site nav (Overview; Browse: Results, Compare families, Versions; Open a file: Analysis file, Conformance,
  Trace replay); a context bar on every experiment view (`analytics/lib/context.js`: a breadcrumb, the experiment's
  views with the open data in every link, the Data line, and "On this page" on long pages); Results addressed by
  `#root=&exp=` (Back, reload and shared links work) with the comparison tray under the families; Compare families
  opens the families chosen on Results; empty pages say what they show and how to open data; choices kept in the
  address; status lines without paths; a hub with the results server's state, three routes and a glossary. Renamed
  pages: Several families is Compare families, Comparison panel is Analysis file.
- Analytics: every path walked and its findings fixed (plan `tmp/by-week/2026-W44/path-fixes-r1-r18.plan.md`; report
  `Projects/VisualizationAndTrace/garden-research/path-investigation.md`). Each fix has an e2e check and a mutation.
  - A run's replay keeps its experiment, family, run and status.
  - Replay is offered only where a trace exists.
  - An address naming what the data doesn't hold says so.
  - Load errors are alerts.
  - A missing results folder is named, with the way on.
  - A withheld experiment shows no run count.
  - More choices are kept in the address (phase, Run accounting's, the replay's).
  - Families are named by their settings, and headings name what is open.
  - Compare families' labels keep what tells rows apart, and say when lines coincide.
  - A chart is one tab stop, with the arrow keys moving among its marks.
  - Market quotes: asks are squares, bids circles.
  - Downloads carry the experiment's name.
- Analytics, round 2 of the path fixes (metaplan `tmp/by-week/2026-W44/round2/METAPLAN.plan.md`, eight lanes,
  partly in parallel), after a UX audit of round 1:
  - **Errors and notices:**
    - errors have their own alert node, cleared by the next change of a choice or the next status;
    - a substitution notice sits under the context bar, is announced, and goes when the family, run, folder or reporter
      chooser changes;
    - Versions names an unknown folder in its address.
  - **Charts:**
    - each chart is a group named by its caption, and describes its arrow keys once;
    - on One family (data opened by link) each dot opens its run;
    - long labels drop a leading timestamp, then whole words from the middle.
  - **Markets:** the legend draws the marks' real shapes, with the CE price in words.
  - **Replay:** a run's replay shows its status and notice, grid or not.
  - **Results:** the focused Summary heading names the experiment.
  - **Missing folders:** the hub and Results name a missing folder with its path, and the command in code style.
  - **Tests:**
    - a slow, self-starting paths suite (`analytics/tests/paths/paths.mjs`, 25 journeys);
    - a synthetic trend fixture (`fixtures/trend-sweep`) for research task N14;
    - `mutations.mjs --file` and per-lane `tests/budgets.d/`.
- Analytics, round 3 (the items left open; plans `tmp/by-week/2026-W44/round3/`):
  - **Run links.** On One family (data opened by link), each run's dot is a real SVG link to its run page (UX-256).
    You chose the run page over the replay. A new tab, a middle click and copying the link work natively.
  - **Focus and target size.** A focused dot gets a ring on the dot itself (UX-264). The run ids in the value-per-run
    table are links to the same runs, a larger target than the 8 px dots (UX-265).
  - **Shared code and tests.** Run addresses come from `viewHref` (UX-266); tests cover the arrow keys and the
    description (UX-267).
  - **Budgets.** Choice budgets were lowered to the measured counts (82 numbers), then One family pages were raised
    by one link per run for UX-265, with the reason in `budgets.json`'s note.
  - **Main merged in.** `origin/main` was merged into the branch. The daily summary was joined by appending; the
    security log is main's bytes plus this branch's rows.
  - **Cleanup.** The round-2 lane worktrees were removed.
- Analytics: pinned chart settings (plan `tmp/by-week/2026-W45/pinned-controls/`). On One family, Compare families,
  Replay, Run accounting and One run, the settings stay at the top of the window while scrolling (`pinOnScroll`, for
  every `[data-pin]` block): a placeholder keeps their space, scroll padding keeps focus clear of them, and the bar
  is a group named for what it governs, for screen readers only (no line of text is shown above the settings). A bar taller than a third of the window is not pinned; there a "Settings" button opens the
  settings as a panel over the page. Charts are now measured before they are
  emptied, so a redraw near the bottom of a page no longer pulls the scroll position up. `@ux-designer`'s audit
  (UX-300..306) is applied, except two hand checks (below). Checks: `tests/pages/pinned.mjs`, proven by the 25
  mutations in `tests/mutations.d/pinned.mjs`.
- Analytics: an "Average line" dropdown on One family and Compare families draws the trajectories' thick line as the
  median (the default) or the mean at each sample (`?avg=mean`); `bandByTick` gives each sample's mean, and the
  trajectories' tables add a mean column. Checks: `tests/pages/avg_line.mjs`, proven by `tests/mutations.d/avg_line.mjs`
  (15 mutations).
- Analytics: each run against the median and the mean (plan `tmp/by-week/2026-W45/run-marks/`). One family and
  Compare families have one page-level "Show each run" toggle and "Run opacity" slider, kept in the address
  (`?runs=hidden`, `?opacity=`). They act on every chart that draws runs: the trajectories' run lines (now drawn on
  Compare families too, under each median) and the values next to the mean (a dashed mean line through One family's
  dots; each family's runs behind its ringed mean on Compare families; each completed run's value by the running mean,
  at its place in seed order). A "Runs drawn as" box draws the trajectories'
  runs as points (the default) or lines (`?runsas=lines`). Hovering a run shows its tooltip (run, status, nearest
  sample) and lights the whole run up. Captions follow the toggle. `@ux-designer`'s
  audit (UX-280..289) is applied. Checks: `tests/pages/run_marks.mjs`, proven by the 57 mutations in
  `tests/mutations.d/run_marks.mjs`. Existing checks that counted every circle in a dot-and-interval chart now count
  the mean marks only.
- Analytics: the paths users are expected to follow are drawn as steps (plan `tmp/by-week/2026-W44/paths-cta/`; path
  map by `@ux-designer`; built in three parallel lanes).
  - **Next steps.** Each view has a "Next steps" bar with one filled primary step and up to three outlined ones. The
    Summary's primary depends on the data: run accounting first when runs did not complete.
  - **Row actions.** In tables, families, runs and experiments are bold row actions with "›".
  - **Empty pages and the hub.** Empty pages offer buttons. The hub has one primary step, and its duplicate links are
    gone.
  - **Tabs.** The experiment's tabs are a flat underlined strip, so they never look like buttons. A narrow strip scrolls
    with faded edges.
  - **Checks.** The e2e suite checks every screen for at most one primary step, no button styling on tabs, crumbs or
    nav, and no plain path link in the main area. Budgets were raised by each page's bar, with the reason recorded.
- `check-report.schema.json` (public) accepts two more `kind` values, `stream` and `runs`, for the two new check
  runners (additive: every earlier report still validates).

- `Grid.locale_for(..., expose=(...))` (Endo.js `localeFor(agent, radius, moore, moveRadius, { expose })`): the view's
  `neighbours()` returns read-only `Neighbour` facets (`aid` plus the exposed attributes, copied at the call; values only
  int, float, str, bool, None or tuples of these; properties, descriptors and `_names` refused), and `tally(name)`
  returns counts of an exposed attribute (the WIT census pattern). Every in-repository model and example uses them; the
  Schelling census counts with `tally` (Schelling about 13% slower in Python and about 20% in Endo.js than with raw
  objects, medians of 5 interleaved runs, because every value read is checked; results byte-identical; models that do
  not use facets are unaffected).
- `baseagent.Augmentation`: the marker base of an augmentation capability; `augment.ModelAccess` subclasses it.

- `Endowment.replaced(**caps)` (Endo.js `.replaced(caps)`): the explicit swap of capabilities already held, e.g. an
  attenuated handle for a broader one; the authority root's deliberate act.
- `Grid.locale_for(..., move_radius=None)`, `LocaleView.radius`, `LocaleView.move_radius`, `Grid.cell(cell)`,
  `Grid.offset(a, b)`, `Grid.within(a, b, radius, moore)` (Endo.js: `grid.cell`, `grid.offset`, `grid.within`).
- STABILITY.md lists `augment.gateway_client.UnsafeSocketDirectory` and `check_socket_directory`, which the module has
  exported and the public protocol spec has named since 2026-10-12 (`9d684445`).
- Docstrings for 16 public names that had none (the caveat constructors, `augment.sealed.KINDS`, the gateway client's
  constants, `STRATEGY_NAMES`, `INSTITUTIONS`, `v15.WORLDS`, `v15.resolve_arm`, `CallLog`). No behaviour change.
- Documentation site and interactive API explorer, modelled on agentteams' (MkDocs Material; `mkdocs.yml`,
  `docs_src/`). The API reference covers exactly the public surface in `STABILITY.md` and is generated from the source
  by `scripts/build_api_site.py` (AST only, no imports), which also writes `docs_src/explorer/api.json` and a
  byte-identical copy of the Endo.js core for the explorer; `tests/test_api_site.py` fails while any of them is stale
  and runs the pages' examples. The explorer (`docs_src/explorer/`) searches the API and runs the Endo.js core in the
  browser: the Endowments view and the reference models (see below). `.github/workflows/docs.yml` builds with `--strict` and
  deploys to GitHub Pages only once the repository is public. `tests/e2e/api_site_e2e.mjs` is the Playwright check run
  before a launch. No package code changed.
- The documentation site is now a full site: Get started (with the ZI-vs-LLM tutorial), How it works (a new
  Architecture page), Models (a page per reference model, with its grants and parameters generated from the source and
  a runnable example), Guides (writing a model, designing capabilities, adding an LLM, reproducibility, porting,
  visualizing), Reference (API, command-line checks, trace format, JSON Schemas, WIT, glossary) and Project. The tests
  run every Models and Guides example and check it prints the output its page shows.
- The API explorer's Schelling tab is now **Models**: choose Schelling, Sugarscape, Sugarscape with trade, ZI traders
  or Axtell firms, change settings, step or play, inspect any agent, and link to the run. Every view opens with what it
  answers, what runs and how to read it. The Endowments view can now show an agent from the running model (looking never changes
  the run), and its Model menu picks the model: choosing another starts it in Models with default settings. The
  Models tab keeps the chosen model when you switch tabs. The explorer runs under SES `lockdown()`, as the viz app does.
- `ports/endojs/engines.mjs`: one adapter per Endo.js model for interactive viewers, through public accessors only;
  `SugarscapeExchangeModel.twoGoodCells()`, a read-only accessor it uses. No model's behaviour changed.
- `wasm/scripts/check-artifacts-fresh.mjs`: a read-only check of the operator-built WASM artifacts against the tree.
  It reads each build's `BUILD-INFO.json` (commit and source paths) and reports FRESH, STALE, DIRTY-BUILD,
  UNKNOWN-COMMIT, UNVERIFIABLE, IMPORT-GAP or DEPENDENT-STALE, lists artifacts no build records, and names the script
  that rebuilds each; exit 1 unless all are fresh. It uses `git --no-optional-locks`, so it never locks a checkout in
  use. Run it at each merge that touches `ports/` or `wasm/` (`wasm/scripts/README.md`).
- Two site pages: **Security model** (what least authority protects against, the layer and the tests behind each
  rule, the confinement layers A to C, and what it does not cover, with Dennis and Van Horn 1966, Saltzer and
  Schroeder 1975, Hardy 1988 and Miller 2006) and **Known limitations**. The explorer's ZI view gains a table of every
  trade. The site uses system fonts (`theme.font: false`): no page requests Google Fonts.
- The Endo.js core refuses an augmentation beside a `LocaleView` that returns neighbour objects, as the Python core
  does: `markAugmentation(cap)` / `isAugmentation(cap)` (exported from `core/index.mjs`) mark a capability that reaches
  a model; a view minted without `expose` is marked by `localeFor`; `makeEndowment`, `augmented()` and `replaced()`
  refuse the pair (`TypeError`). Marks are registry-symbol own properties set before hardening, so they hold across
  copies of the module; a mark can only add a refusal. No in-repository model combines them (Schelling mints with
  `expose`). `tests/test_endojs_augmentation_view.py`.
- CI's pytest job installs Julia 1.12.7 (the conformance job's release tarball, sha256 checked; `JULIA_PKG_OFFLINE`),
  so `tests/test_port_reach_julia.py` runs there instead of skipping (@security CONDITIONAL PASS, 2026-10-23).
- The WebAssembly builds that wrote no provenance record now write one: `build-rust.sh`, `build-ccpp.sh`,
  `build-cxx.sh`, `build-python.sh`, `build-julia-component.sh` and `wasm/probes/inguest/build-probes.sh`, each into
  its own directory, after clearing its transpiled output, so `check-artifacts-fresh.mjs` can check every build.
- `.github/workflows/docs.yml` now runs when any page source changes (`models/`, the included `docs/` files, `wit/`,
  `LICENSE`, the vendored SES), checked by a test.

### Changed
- An `Endowment` holding an `Augmentation` refuses a `LocaleView` minted without `expose` (`ValueError`), so a possibly
  adversarial holder never receives neighbour objects (Jim's ruling of 2026-10-22). No in-repository code combined them.

- `Endowment.augmented()` (Python and Endo.js) refuses a name the endowment already holds (`ValueError`; Endo.js
  `TypeError`) instead of silently replacing it, as its docstring always promised ("never removes authority"). Shipped
  in 1.1 as a defect fix against that documented contract (Jim's ruling of 2026-10-22, with `replaced()` below for
  explicit swaps). No in-repository caller relied on replacement.

### Deprecated
- `LocaleView.neighbours()` on a view minted without `expose` (it returns agent objects): a `DeprecationWarning`, once
  per process; facets become the default in 2.0. The test suite turns this warning into an error, so no in-repository
  caller uses the object path.

### Fixed
- Analytics: One run opened from your disk after a link showed the disk data under the linked experiment's name, and
  its links opened the other experiment's files (UX-214).
- Traces the CDA market writes (`CDATrace`) failed `python -m baseagent.checks.trace` with HALT ("unknown property
  'metadata'"): the trace schema now allows an optional `metadata` object, which renderers ignore. The CDA model is
  unchanged.
- viz: the Sugarscape and DGA adapters read the field through the models' public accessors (`sugarCells()`,
  `twoGoodCells()`) instead of their private state; traces are byte-identical before and after. The README and
  comments no longer say the native columns replay traces: they run live through `viz/live-server.mjs`. The unused
  trace-replay engine is marked so and kept.
- The Sugarscape documentation states one departure: the ports kill an agent only below zero sugar, where rule M as
  restated by Izquierdo et al. (2009) kills it at zero or below.
- The C, C++, Rust and Julia ports now enforce the `locale` reach bound as the Python and Endo.js cores do: radii fixed
  at mint (C++ and Julia gain `move_radius`), moves only to the current cell or an empty candidate cell (Schelling,
  Sugarscape rays, DGA rays unwrapped on the bounded split map), frac_at within the move radius, cells validated.
  Refusals: C return codes (an API contract only), C++ `std::out_of_range`/`std::invalid_argument`, Rust
  `Result<(), MoveRefused>` (**port API change**: `Locale::move_to`, `SugarView::move_to`, `Grid::place`/`move_agent`,
  `frac_at` now return `Result`), Julia `ArgumentError`. Every model's trace and stream output is byte-identical
  before and after (seeds 1, 7, 42; C 42 pairs, C++ 80 files, Rust 74, Julia 42), each bound mutation-tested
  (`tests/test_port_reach_{c,cpp,rust,julia}.py`). The Julia core also gains the opt-in `expose` facets and `tally`.

- `wasm/demo/model-hosts.mjs`: the guest-facing `View` now checks every request before it reaches the world: integer,
  in-range cells; a move only to the current cell or a cell in the world's own candidate set (Schelling: wrapped
  Chebyshev <= 6 and empty; Sugarscape and DGA: rays within vision, unwrapped on DGA's bounded split map); at most one
  move per activation; no move for a dead agent; `resourceAt` only within sight; ZI posts only integers in the poster's
  no-loss band. Refusals change nothing, never throw (a throwing import traps the guest) and are counted host-side
  (`ctx.refusedMoves`, `ctx.refusedReads`, `rejectedPosts`). Every world's output is byte-identical on honest runs, with
  zero refusals (33 world/seed runs). `wasm/host/host.mjs`, which hands its guest whatever grid and market the driver
  supplies, checks what it can without knowing them: a cell read once into two non-negative integers; a move only to
  the current cell or a cell in the grid's own `emptyCells()`, at most one per `control.activate()`; a read only where
  the grid's optional `canSee` allows; a finite price. The grid's extent, dead agents and the price band are the
  supplier's (`control.stats().refused`). Tests: `tests/test_wasm_host_boundary.py`, mutation-checked.

- **The spatial capability's reach is now fixed at mint** (ABM audit KF-01; a defect fix with a strict default, Jim's
  ruling of 2026-10-22). `LocaleView` docstrings promised a view scoped to the agent's neighbourhood, but a `radius`
  argument reached the whole grid and `move_to` went anywhere, even off the grid. Now, in `baseagent/space.py` and the
  Endo.js core: perception (`neighbour_cells`, `neighbours`, `occupant`) is capped at the minted `radius`;
  `empty_cells` at `max(radius, move_radius)`; `move_to` accepts only the current cell or an empty cell within
  `move_radius`; Endo.js `fracAt` only cells within `moveRadius`; `Grid.place`/`Grid.move` validate cells (wrap on a
  torus, refuse off a bounded grid) and store wrapped plain integers. Anything else raises `ValueError` (Python) or
  `RangeError`/`TypeError` (Endo.js). **Migration:** a model that lets agents move farther than they see passes
  `move_radius` to `locale_for` (Endo.js: `localeFor(agent, radius, moore, moveRadius)`). The shipped models do: the
  Schelling census, and the Sugarscape `SugarView`/`ResourceView`, whose `move_to` now accepts only rule-M candidate
  sites (Python and Endo.js). Every committed Python and Endo.js sample trace regenerates byte for byte, and plain-run
  timing is unchanged within noise (`Projects/ABMBestPracticesAudit/remediation/2026-10-22-kf01.md`). Its open part, neighbour objects and the other ports, is closed by the
  entries above (neighbour facets; the language ports' reach; the WASM hosts' boundary).
- `ports/README.md`, `ports/endojs/README.md`: stale figures re-measured, each labelled with its settings, command and
  commit (Endo.js Schelling 0.917 -> 0.928 since `8b906111`; Sugarscape 211 -> 241 since `fefebe62`; C Sugarscape
  229 -> 249); the stale test count dropped.

### Known issues
- Deferred to 1.1.x or `main` (Jim, 11 November 2026): CX-4b; the researchteam Layer 2 sync at the 1.1 pins (done on `main`, #352); removing
  the S-10 section from `.claude/CLAUDE.md` once every rendered surface carries the 2026-10-29 text (done on `main`;
  see [Unreleased]); the stale
  `"frozen_surfaces": ["codex"]` entry in `brief.json` (Codex is unfrozen by D73); and a re-check of the
  orchestrator roster.
- The eight `retrieval-*.reference.md` files still name the retired `scripts/sync_project_rules.py`; agentteams' shrink
  policy keeps them until a later render.
- `baseagent.analytics.adapters.exp1` looks for final events under `final/events_vN/`, but the folder is
  `final/events_final_vN/`, so `--events` copies nothing for final records (found 11 November; not fixed in 1.1.0).
- The `test_lean_roles_keep_their_commands` cases of `tests/test_codex_confine_hook.py` fail where the `mathagents`
  package is absent or older than the pin, by design (the hook fails closed); CI deselects them.

## [1.0.1] - 2026-10-19

A patch release on `release/1.0`. It fixes the 1.0.0 known issue (installed wheels refused every paid stage), moves
researchteam to `v1.0.2`, and freezes the Codex surface through `brief.json`. The package code is `v0.2.3`'s, unchanged
apart from the version string (the pre-tag diff is measured against the newest `v0.2.x` tag; see `docs/release-policy.md`).

### Fixed
- One confinement launcher: `serve/deploy/confine-run.sh` is now a wrapper that execs `sandbox/confine-run.sh`,
  agentteams' emission (sha256 `37e85209…`). It had stayed a second copy of the 2026-09-01 emission (`688a5cbc…`),
  without the default-deny guest environment and the signing-key read-exclusion, while the parity test pinned the
  old bytes. The test now pins `sandbox/` to agentteams' emission and checks `serve/deploy` is only the wrapper.
- The Goose adapter (`augment/backends/goose_adapter.py`), confined mode: under the launcher's default-deny
  environment it forwards, by name, the provider key only when a credential is present, Goose's provider settings
  (`GOOSE_PROVIDER`, `GOOSE_MODEL`, `OLLAMA_HOST`) and any `confine_env_allow` names; it sets `GOOSE_SANDBOX=1` and
  `GOOSE_DISABLE_KEYRING=1`; it excludes `~/.config/goose/secrets.yaml`; and it refuses `egress="host"` with a
  forwarded key unless `accept_open_egress=True` (`experiments/live/run_live.py --egress host` opts in). Residual:
  the launcher puts a forwarded value on bwrap's or `env -i`'s command line, visible in `ps`; run keyed, confined
  agents on a single-tenant host. @security CONDITIONAL PASS, 2026-10-23.

- On an installed wheel, the uniformity conformance gate failed closed, so every paid stage was refused:
  `uniformity_manifest.EVIDENCE_ROOT` resolved to site-packages, where the manifest's reasoning_reporting evidence files
  did not exist. The wheel now ships them byte-identically under `baseagent/production/_harness/` (a `setup.py` build
  hook, sha256-checked against the manifest at build time); `conformance` and `uniformity_manifest` resolve the evidence
  root to that copy when installed and to the checkout otherwise, and missing or altered files still fail closed. The
  0.2 code identity gains the two evidence files; the documented build inputs (`docs/operator/install-0.2.md` step 1,
  `docs/operator/release-0.2.0.md`) and t31/t32 export them; `tests/test_installed_02.py` checks an installed layout.
  Cherry-picked from `v0.2.3` (`d6c0075`); the manifest, its hashes and the policy pin are unchanged.

### Changed
- `toolchain.lock`: researchteam `v1.0.2` (`10a36758`), which honours `frozen_surfaces` in the autosync gate and in
  `researchteam update` (from 1.0.1), and whose `scripts/bootstrap_toolchain.sh` installs `agentteams[signing]` under
  S-10 pins so Ed25519 gate checks work in a derived `.venv` (#100); agentteams stays `v1.0.0` (`cc5b8c9e`); mathAgents
  stays `v1.0.0` (`04b5ec86`). Layer 2 adds researchteam's managed `.env` ignore block.
- `brief.json`: `"frozen_surfaces": ["codex"]` (D63, Jim 2026-10-19). researchteam never writes `.codex/`,
  `.agents/skills/` or the root `AGENTS.md`; `.researchteam` records the frozen set. Unfreezing needs a signed
  `unfreeze-codex` row and is refused until agentteams 1.0.x.

### Known issues
- With Codex frozen, every bridge refresh is skipped, so `references/bridges/copilot-vscode-to-{claude,generic,goose}`
  stay at their last render; agentteams' drift check (`stale_detector`) reports stale-bridge findings when
  `.github/agents` changes. Expected while Codex is frozen; retiring the bridges is a later decision.
- Goose's `AGENTS.md` content and its bridge inventory (read by `.goose/recipes/bridge-orchestrator.yaml`) no longer
  refresh. Goose stays switched off; before switching it on, refresh or retire that inventory (after the readfs path fix
  and a deny test).
- `tests/test_installed_02.py::test_installed_round_trip` (opt-in: `BASEAGENT_WHEEL_PYTHON`) fails on the 1.0 line,
  as it already did on 1.0.0: Experiment 1's driver defaults to `experiment1_v16.json`, which declares the 0.2 commit,
  so it refuses a 1.x wheel by design (Experiment 1 runs on its pinned v0.2.x wheel; the round trip passes on v0.2.3).
  The installed-layout tests of the fix pass.
- The other 1.0.0 known issues stand (Goose launcher, Codex interop, D68, citation-audit backlog); autosync stays paused
  until it is re-enabled under its own @security row.

## [1.0.0] - 2026-10-19

Tagged `v1.0.0` on `release/1.0`. Release candidate: `v1.0.0-rc.1` (2026-10-19, `59fbf3c3`), the shipping candidate
under the shared release policy draft 9; this release differs from it only in the version, the pins and the
re-rendered agent infrastructure.

The coordinated 1.0 (D51, Jim, 2026-10-16; `docs/release-policy.md`): baseAgent is released with agentteams,
researchteam and mathAgents, last in the joint cut. The package code (`baseagent/`, `augment/`, `serve/`) is `v0.2.2`'s,
unchanged apart from the version string (operator ruling 2026-10-18: the pre-tag diff is measured against the newest
`v0.2.x` tag), with a semantic-versioning promise for the public surface in `STABILITY.md`.
The agent infrastructure is synced to agentteams 1.0 for Copilot, Claude and Goose (Codex and AGENTS.md stay frozen
for 1.0, D63, and become orchestrator-only, D52, with agentteams' 1.0.x Codex interop backport) and the `proofs`
extra is pinned to mathAgents 1.0: at rc.1 to their signed release candidates, at this release to their signed
`v1.0.0` tags, each as the peeled commit of a verified tag. Tags are SSH-signed by Jim (D53). Kevin's sign-off on the
Experiment 1 hand-back package (#123) is a gate; Experiment 1's final runs stay pinned to a v0.2.x wheel (`release/0.2`;
v0.2.1, which amendment T5-1 moves to v0.2.2). The
confinement integrations from agentteams (the current launcher for Goose-augmented agents, the runner, readfs for
goose, Codex under the launcher) follow in 1.1.0.

### Changed
- `STABILITY.md`: the version policy is semantic versioning from 1.0.0; `release/1.0` is cut at the first release
  candidate and takes backports only (`docs/release-policy.md`).
- `pyproject.toml`: Development Status 5 (Production/Stable).
- `toolchain.lock` is release-locked (`.tag=` lines) and pins agentteams `v1.0.0` (`cc5b8c9e`) and researchteam
  `v1.0.0` (`a21e7db7`); the `proofs` extra pins mathAgents `v1.0.0` (`04b5ec86`). At rc.1 they were agentteams
  `v1.0.0-rc.14` (`c22aca0e`), researchteam `v1.0.0-rc.3` (`3358b6c2`) (#147) and mathAgents `v1.0.0-rc.1`
  (`e370a037`) (#153). Each pin is the peeled commit of a tag verified against the release key
  (`references/pin-evidence/`).
- Layer 2 from researchteam `v1.0.0`: `scripts/check_citation_integrity.sh` (researchteam #87) now finds a repository
  `references/*.bib`, reports a cited deliverable with no bibliography as `DEFECT[NOBIB]`, and exits 2 instead of
  passing when it can't write its temp directory.

### Known issues
- Goose-augmented runs with `confine="auto"` (`augment/backends/goose_adapter.py`) use `serve/deploy/confine-run.sh`,
  agentteams' launcher of 2026-09-01 (75ec59be), which has not been re-run against the current escape tests and lacks
  the later protections (default-deny guest environment, signing-key mask, control-plane protection). Do not rely on
  it for adversarial confinement before 1.1.0, which replaces it.
- Codex is frozen for 1.0 (D63, D67): `.codex/` and `AGENTS.md` stay as committed, and the mathAgents sync renders
  Claude and Goose only. They become orchestrator-only with agentteams' 1.0.x Codex `write_policy` interop backport.
- mathAgents v1.0.0 carries its own M6 pilot notes unconditionally into @statement-formalizer, @proof-strategist and
  @tactic-planner (instructions to write artifacts with agentteams_runner `write_file`; @statement-formalizer also
  `run_command`). baseAgent grants none of those tools, so nothing writes and D39 holds: the orchestrator is the only
  writer. Granting any write-capable tool, MCP server or settings entry to those agents is a HALT until mathAgents
  makes the notes conditional on the brief's `mcp_grants` (mathAgents #53, planned for v1.0.1; D68).
- The Goose recipes name `scripts/goose-readfs-mcp.py`, but the pinned server is at `.agentteams/bin/goose-readfs-mcp.py`.
  Goose stays switched off until the path is fixed and a deny test passes (@security).
- Experiment 1's final runs stay pinned to a v0.2.x wheel (v0.2.1; amendment T5-1 moves it to v0.2.2): the T5-1 gate
  binds that wheel's SHA-256, so a 1.0.0 wheel is refused for paid runs by design.
- Autosync stays paused (`agentteams-sync.yml` disabled, D49): researchteam 1.0.0's autosync gate fails on
  Codex-frozen consumers, fixed in researchteam 1.0.1. baseAgent's joint soak was waived for that reason (shared
  release policy draft 9; Jim, 2026-10-19).
- The citation-integrity audit (`bridge citation-audit`) does not pass on baseAgent's projects: 101 DEFECT findings
  (38 LINK, 22 META, 37 REFURL, 4 NOBIB in `Projects/AgenticCapital` working folders). The audit gates no build or
  test; the backlog is triaged after 1.0.

### Fixed (documentation)
- `docs/residuals-register.md` R2: the macOS launcher's reference build passed the deny test on 2026-09-01
  (`docs/runbooks/confine-run-macos.md`); the committed copy is older and is replaced in the next release.
- `wasm/README.md` no longer lists the in-component SES deny-probe as open (PASS 2026-08-30,
  `serve/deploy/denyprobe/README.md`).
## [0.2.9] - 2026-11-03

A correction to GPT-6 Luna's entry in the uniformity manifest. Its core profile now states `"temperature": null`, as
`claude-haiku-4.5`'s does. No code changes. The request Luna sends, its `params_digest` and `context_digest`, and the
policy pin are all unchanged: temperature is still not sent. A test now checks every manifest profile against the
configuration's required keys.

### Why

Experiment 1's configuration requires the key `temperature` in a model profile. The 0.2.8 entry left it out, so
`resolve_arm` refused Luna when a market run's manifest was built, a step the screen doesn't reach (Kevin Vallier's
report of 3 November 2026). Environments on earlier wheels are unaffected.

## [0.2.8] - 2026-11-03

A roster addition for Experiment 1: GPT-6 Luna (`openai/gpt-6-luna`) at OpenAI (`openai`), with reasoning effort
"none", in the core condition only, and the backend change it needs: `augment/backends/openrouter.py` now handles an
endpoint's long-prompt price tiers. No market, agent, prompt, driver or analysis code changes. The uniformity manifest
(every entry's `context_digest`), one endpoint snapshot, one evidence file, the policy pin, the pricing check's roster
and the tests that pin them change.

### Why

Kevin Vallier proposed Luna on 26 October 2026 and agreed the entry on 3 November 2026, with the temperature caveat. In
his checks on the reliability screen's 240 prompts, from his own account, Luna with reasoning effort "none" reported 0
reasoning tokens on every reply. Capped at 8 output tokens it answered all 240, every reply usable, at 5 output tokens
per reply, every call served by OpenAI, for $0.017 in all. With `require_parameters`, OpenRouter refused temperature
0.0 and 1.0 for this endpoint ("No endpoints found that can handle the requested parameters"). So Luna runs at OpenAI's
documented default temperature and has no temperature-zero cells. Entry: Jim Caton, 3 November 2026.

### Added

- **Manifest entry** `gpt-6-luna` core only. Its profile sends reasoning `{effort: "none"}`, at most 8 output tokens
  and seed rule `call-identity-v1-int31`, and no sampling parameter: the `openai` endpoint lists none of them.
- **Snapshot** `augment/backends/snapshots/openai__gpt-6-luna.endpoints.json` (sha256 `262392101a688723…`, fetched
  2026-11-03T16:26:39Z): OpenRouter's public endpoint listing. The pinned `openai` endpoint's standard price is $0.10
  per million input tokens and $0.50 per million output tokens.
- **Evidence** `experiments/harness/evidence/gpt6luna_probes_2026-11-03.json` (sha256 `a22e823bc9f3c683…`): the
  summaries of Kevin's three checks (26 October reasoning, 2 November capped, 3 November temperature), copied verbatim.
- **Policy rows**: six `provider_fixed` rows for `gpt-6-luna` @ `openai`, each equal to the core standard:
  - `temperature` 1, `top_p` 1, `frequency_penalty` 0 and `presence_penalty` 0, OpenAI's documented defaults (OpenAPI
    spec, openai/openai-openapi commit 73e5f9e0). The temperature row is approved by Kevin and Jim with the caveat;
    the others rest on gpt-4.1-mini's documented basis;
  - `top_k` and `min_p` 0 under the absent-sampler rule, as for gpt-4o-mini and gpt-4.1-mini.
- **Policy pin** `fd3313f8…` (was `9c2f7a7b…`).

### Changed

- **Long-prompt price tiers** (`augment/backends/openrouter.py`; Jim Caton, 3 November 2026). Luna's listing carries
  `pricing.overrides`: higher prices from 272,000 prompt tokens. Before 0.2.8 any such field failed every price read
  closed, so Luna could not be priced, reserved or drift-checked. Now:
  - `endpoint_tariff` accepts `overrides` only as a non-empty list of tiers, each with an integer `min_prompt_tokens`
    above 0 and every other value a valid price; anything else still fails closed. The tariff it returns is the base
    rate, unchanged for every caller: a tier is never a priced component.
  - `endpoint_tier_floor` gives the lowest tier threshold, or none.
  - Before a call (`answer` and `build_request`), a request whose prompt could reach that threshold is refused with
    `ProfileMismatch`, and no call is made. The bound can't undercount: the prompt's UTF-8 bytes plus 64 tokens for
    the message template (`TIER_MARGIN_TOKENS`). Experiment 1's prompts are about 690 tokens.
  - After a call, a reported `prompt_tokens` at or above the threshold is never priced at the base rate. It is named
    in `usage_invalid`, and the count is kept as `tier_breach`. The coordinator settles it at its reservation and
    halts the directory (an accounting halt), as for any invalid usage.
- **Every entry's `context_digest` changes in 0.2.8**, because it binds `openrouter.py`'s sha256. All 25 entries are
  rebuilt; the digest rebuild changes neither `params_digest` nor the policy pin. The 0.2.5 Gemma 4 test fixture is
  rebuilt the same way. Endpoints without tiers behave exactly as before. Models already running keep their own
  environments and wheels (0.2.7 and earlier), pinned to their own digests.
- **A changed dated model name is blocking drift** (`experiments/harness/check_snapshot_drift.py`; Jim Caton,
  3 November 2026). The endpoint `name`, which carries the dated model version ("OpenAI | openai/gpt-6-luna-20260922"),
  joins the blocking fields, matched by tag. A live check of all 18 snapshots on 3 November 2026 found no name that
  differs from its snapshot, so the rule applies to every snapshot. The script is not part of the code identity or of
  any digest.
- **The flex and priority tiers** (Jim Caton, 3 November 2026: record and reconcile, no code change). OpenRouter's
  receipt names the provider "OpenAI" for the pinned `openai` endpoint and for `openai/flex` and `openai/fast` alike,
  so the receipt can't tell them apart; costs are recorded per call and reconciled against the standard rate in the
  cost report after the screens.
- **The pricing check's roster** (`experiments/harness/manifest_preflight.py`) names `gpt-6-luna` and prices it at core
  only (`PRICING_CORE_ONLY`), because it has no t0 entry.

### Unchanged

`allowed_exceptions`, `policy_exceptions` and `reasoning_reporting` are unchanged: reasoning is sent, and provider
"OpenAI" already has its reporting row. The other entries' profiles and `setup.py` are unchanged; the wheel carries
the new manifest, pin and backend as it carries every release's. `simulation_code` changes, because it covers the
backend, the manifest and the snapshots, so 0.2.8 needs its own configuration (v21) and approval. The runs pinned to
0.2.7 are unaffected.

## [0.2.7] - 2026-10-22

The run-level reasoning rule for Experiment 1, decided by Kevin Vallier as PI on 22 October 2026, with Jim Caton's
support. The manifest, the snapshots, the policy pin and the backend are unchanged.

### Why

gemini-3.1-flash-lite, whose lowest thinking level is "minimal" rather than off, stopped its v18 cohort-2 confirmatory
runs on one reply that reported 2 reasoning tokens, in 117,213 attempts. Under 0.2.6 any reasoning reply halts the whole
model directory, and lifting a halt starts a new cohort. At that rate the remaining confirmatory runs would very likely
meet more such replies, so gemini could not finish.

### Changed

- **A reasoning reply in a MARKET RUN no longer halts the model directory** (`baseagent/production/llm_runner.py`). The
  reply never reaches the market, as before, and its receipt keeps its meta as evidence. Then:
  1. a `set_aside` record (`why: reasoning`) is written into the run's journal and `ReasoningSetAside` stops the run;
  2. `run_task` moves the journal aside as `<key>.journal.jsonl.reasoning-<k>`, where it is kept and never published;
  3. it appends the case to `REASONING_SET_ASIDE.jsonl` (cohort, cell, phase, seed, run key, journal, receipt, reason);
  4. it makes a fresh run on the **same seed**, so the pre-registered seed list is unchanged.

  The ledger row is written before the move, under the name the move will give, and is never written twice, so a
  stop at any point neither loses nor double-counts a case. A journal that carries the record, left by a process that
  stopped before the move, is set aside on the next attempt. The retry is a loop in `run_task`, not recursion. On reopening, `_rebuild` treats a recorded set-aside as resolved, not as a new halt. `reasoning_set_asides()`
  reads the ledger.
- **The cap.** The directory still halts (`ReasoningBreach`) when a cell's set-asides in the current cohort and phase
  exceed 5% (`REASONING_SET_ASIDE_SHARE`) of its planned runs, or when no planned size is known. `Coordinator.run` records
  the planned runs per (cell, phase) from its task list, and refuses a task list that repeats a (cell, phase, seed).
  Every stage entry point passes its stage's whole seed list, so the denominator is that cell's planned runs.
- **Cohort rollover** now also moves set-aside journals (`*.journal.jsonl.reasoning-k`, and the existing
  `.unstarted-k`) into `cohort<k>/`, so they never count as the new cohort's records.
- **Standalone calls are unchanged:** a reasoning reply in a screen or a diagnostic record still halts the directory.

### Unchanged

The detection of reasoning is unchanged: `reasoning_tokens` above 0 or unreported, `reasoning_present`, and `<think`.
The analysis code is unchanged: a set-aside run never publishes a result, so the analysis sees one result per seed.
`simulation_code` changes, because it covers `llm_runner.py`, so 0.2.7 needs its own configuration (v20) and approval.

## [0.2.6] - 2026-10-22

A roster change for Experiment 1, prepared for Kevin Vallier's decision as PI: Gemma 4 31B (`gemma-4-31b-it`) moves
from Crusoe (`crusoe/bf16`) to DeepInfra's fp8 endpoint (`deepinfra/fp8`). No market, agent, prompt, driver, backend or
analysis code changes. The manifest and the tests that pin it change; the snapshot and the policy pin don't.

### Why

Crusoe's capacity on OpenRouter refused 117 of 596 calls (19.6%) in a 20-minute probe, up to 9 in a row. Experiment 1's
core screen for Gemma 4 stopped under Part A item 22 after Crusoe refused 18 of its first 80 calls. Under the runner's
exact request, `deepinfra/fp8` refused none of 586, with 0 reasoning tokens, no reasoning fields, and every reply
usable (`Projects/AgenticCapital/integration/gemma4-endpoint-probe-2026-10-22.json`, branch `docs/t51-battery-recommendation-2026-10-22`).

### Changed

- **Gemma 4's core and t0 entries** move to `deepinfra/fp8`. fp8 is R2's stated precision for open-weights models. The
  endpoint lists all eight standard parameters, so every one is sent at the standard value, with no provider-fixed value
  or recorded deviation. Reasoning off is sent and checked on every call. DeepInfra already has a `reasoning_reporting`
  row.
- **R2's named bf16 exception** for `crusoe/bf16` is removed: it admits no entry now, and the manifest refuses an
  exception that admits nothing. R2 itself is unchanged. The exception mechanism stays tested on 0.2.5's Crusoe entries
  (`tests/fixtures/gemma4_crusoe_bf16_v025.json`).

### Unchanged

The snapshot `google__gemma-4-31b-it.endpoints.json`, frozen on 18 October, already lists `deepinfra/fp8`, so it isn't
re-fetched. The policy blocks and their pin, every other entry, and the backend's code are all unchanged.
`simulation_code` changes, because it covers the manifest, so 0.2.6 needs its own configuration and approval.

## [0.2.5] - 2026-10-21

A fix to the reasoning check, for Experiment 1's gemini-3.1-flash-lite. The manifest, the snapshots, the policy pin and
every policy block are unchanged.

### Fixed

- **A thought signature alone is no longer read as reasoning** (a deliberate narrowing of a fail-closed safety check). gemini-3.1-flash-lite at Google Vertex halted on its
  first call of the core screen (kind reasoning-breach, "reasoning_present is True"). It reported 0 reasoning tokens,
  1 completion token and a normal stop. Gemini 3.x attaches an opaque thought signature to its replies, and OpenRouter
  passes it on as a `reasoning_details` entry of type `reasoning.encrypted`. The fail-closed check counted any
  non-empty `reasoning_details` as reasoning. For gemini-2.5-flash-lite with reasoning off, Google AI Studio returned
  no `reasoning_details` at all (`manifest_preflight_2026-10-02_core_probe_gemini-int31.json.gz`).

  `augment.backends.openrouter._signature_only` exempts a reply only when every one of these holds:
  - `reasoning_tokens` is reported, and is exactly 0;
  - `reasoning` and `reasoning_content` are empty;
  - every `reasoning_details` entry is a `reasoning.encrypted` dict whose keys are only `type`, `data`, `format`, `index`
    and `id` (any other key, text or summary included, withholds the exemption);
  - the content is a plain string without `<think`.

  Such a reply has `reasoning_present` False, and its meta carries `reasoning_signature_only: true`, written only then
  (like `usage_invalid`), so every exemption is on the record and every other reply's meta is unchanged. Anything else
  is decided exactly as before.
- **Every manifest entry's `context_digest` is re-recorded.** The digest binds the backend module's source, so the
  backend change moves it for all 24 entries. `params_digest`, the snapshots and the policy blocks are unchanged.

  Operator decision: Jim Caton, 21 October 2026. The reading of Part A's entry condition, "reasoning off" as 0
  reasoning tokens and no reasoning text, is put to Kevin Vallier as PI.

### Unchanged

Every other check of the reasoning contract is unchanged: the halt on `reasoning_tokens` > 0, the halt on an unreported
count, and the `<think` test. `simulation_code` changes, because it covers the backend module, so 0.2.5 needs its own
configuration and approval.

## [0.2.4] - 2026-10-21

A roster change for Experiment 1: gemini-3.1-flash-lite at Google Vertex (`google-vertex/global`) replaces
gemini-2.5-flash-lite at Google AI Studio. No market, agent, prompt, driver or analysis code changes. The uniformity
manifest, one endpoint snapshot, one evidence file, the policy pin and the tests that pin them change.

### Why

OpenRouter's upstream quota for gemini-2.5-flash-lite refused calls in waves ("temporarily rate-limited upstream").
Experiment 1's pilot for it stalled at 12 of 50 runs. A probe from a separate account refused 164 of 529 calls (31%)
over 30 minutes, up to 12 in a row. Google has limited access to the 2.5 models since 18 September 2026. Under the
runner's request, gemini-3.1-flash-lite refused none of 1,159 calls, at Vertex and at AI Studio. It reported 0
reasoning tokens with reasoning off, every reply was usable, and it honoured temperature. Operator decision: Jim
Caton, 21 October 2026 (`Projects/AgenticCapital/integration/report-to-kevin-2026-10-21-gemini-replacement.md`).

### Added

- **Manifest entries** `gemini-3.1-flash-lite` core (temperature 1.0) and t0 (temperature 0.0) at
  `google-vertex/global`. Their profile is gemini-2.5-flash-lite's with the slug and provider changed: `top_p` 1, at
  most 8 output tokens, reasoning off, seed rule `call-identity-v1-int31`.
- **Snapshot** `augment/backends/snapshots/google__gemini-3.1-flash-lite.endpoints.json`: OpenRouter's public endpoint
  listing, fetched 2026-10-21.
- **Evidence** `experiments/harness/evidence/gemini31_replacement_probe_2026-10-21.json`: aggregate counts from the
  probe (1,984 calls, $0.31, on Jim's account rather than the T5-1 run account) and the Google documentation checked.
- **Policy rows** for provider "Google" and the exact slug `google/gemini-3.1-flash-lite`, the same recorded
  deviations as gemini-2.5-flash-lite's:
  - `top_k` 64 (fixed, per Google's Gemini 3.1 Flash-Lite model page);
  - `frequency_penalty` and `presence_penalty` undocumented;
  - `min_p` provider-fixed at 0 under the absent-sampler rule.
- **Policy pin** `9c2f7a7b…` (was `ae8c5070…`).

### Unchanged

gemini-2.5-flash-lite's entries, snapshot and policy rows stay, as the record of the model it replaces. The other
entries, `reasoning_reporting` and the wheel's build inputs are unchanged. `simulation_code` changes, because it
covers the manifest and the snapshots, so 0.2.4 needs its own configuration and approval. The runs pinned to 0.2.3
are unaffected.

## [0.2.3] - 2026-10-19

A packaging fix. On an installed 0.2.1 or 0.2.2 wheel the uniformity conformance gate always failed closed, so every
paid stage was refused. The manifest, its entries, its evidence hashes, the policy pin and every policy block are
unchanged. Paid runs stay refused until the T5-1 approval artifact exists.

### Fixed

- **The installed conformance gate now finds the manifest's evidence files.** `check_manifest` reads the evidence
  file of each `reasoning_reporting` row (two `experiments/harness/evidence/manifest_preflight_2026-10-02_*.json.gz`
  files, four rows) relative to `augment.backends.uniformity_manifest.EVIDENCE_ROOT`. That was the repository root in
  a checkout, but site-packages in an installed wheel, and the wheel did not carry the files. So
  `baseagent.production.conformance.verdict()` failed with four "evidence: file ... not found (fail-closed)" failures,
  and `llm_runner.conformance_gate` refused every paid stage (screens, pilot and the rest). Tests and the end-to-end
  rehearsal run from the repository tree, so none of them caught it. Operator decision (Jim Caton, 19 October 2026):
  ship the evidence inside the wheel.
  - `setup.py` reads the list of evidence files from the manifest being packaged. It ships each one
    byte-identically at its repository path under `baseagent/production/_harness/`, beside the manifest and policy
    pin copies. A missing file, a path that is not plain and relative, or a SHA-256 that differs from the manifest's
    fails the build.
  - `conformance.EVIDENCE_ROOT` is the repository root in a checkout (unchanged) and `_harness/` in an installed
    wheel, with the same test that already selects the manifest's copy. `verdict()` passes it to `check_manifest`
    explicitly. `uniformity_manifest.EVIDENCE_ROOT`, the default for other callers, resolves the same way. The files
    are still checked against the manifest's SHA-256. A missing or altered file still fails closed.
  - The 0.2 code identity (`identity.v02_data_files`) now also lists the evidence files. Each is keyed by its
    repository path, so an installed identity still equals a checkout's. Installed, they are verified against RECORD
    like the manifest copy. This adds two keys to `framework_files`, in checkouts and installs alike; nothing else in
    the identity changes.

### Changed

- **The documented build inputs** (`docs/operator/install-0.2.md` step 1, and its copy in
  `docs/operator/release-0.2.0.md`) add the two evidence files to the `git archive` list. `t32_installed_identity.py`
  and `t31_driver_acceptance.py` export them too.

## [0.2.2] - 2026-10-18

Kevin's roster decision of 13 October 2026 for Experiment 1 (consolidated report, item 1): Gemma 4 31B at
`crusoe/bf16` takes gemma's place, and llama's place is left empty. Experiment 1's pins move only through the T5-1
amendment, never through a release, and paid runs stay refused until the T5-1 approval artifact exists.

### Added

- **`google/gemma-4-31b-it` pinned to OpenRouter's `crusoe/bf16` endpoint.** Its public endpoint listing is frozen as
  `augment/backends/snapshots/google__gemma-4-31b-it.endpoints.json` (fetched 2026-10-18T03:16:44Z). The pinned
  endpoint is bf16, status 0, at $0.14 / $0.40 per million input / output tokens, and it lists all eight standard
  parameters. The uniformity manifest (`experiments/harness/llm_uniformity.json`) has core and t0 entries for it:
  every standard parameter is sent, reasoning is sent off (`{"enabled": false}`, as for gemini-2.5-flash-lite), the
  seed rule is `call-identity-v1-int31`, and the provider is pinned with fallbacks off. No `provider_fixed` row is
  needed, so the policy pin is unchanged. The production recipe derives its price from the snapshot.
- **R2's one named precision exception.** R2 stays as it was: open-weights models run at fp8. The checker now reads an
  optional `precision.exceptions` list. A row names one model slug, one pinned endpoint and one quantization, with a
  reason, an approver and a date. It admits only an open-weights entry with exactly that slug and endpoint whose
  snapshot quantization is the row's. Any other entry fails R2 with the same message as before. A malformed,
  duplicate, "pending" or unused row fails. The block sits beside R2 in `precision`, outside the policy pin. The
  manifest has one row: `google/gemma-4-31b-it` at `crusoe/bf16`, bf16, "Kevin's roster decision of 13 Oct; sole
  open-weights model". Its approver is Kevin Vallier (PI), who chose this option and asked to be recorded as the
  approver (PR #150 comment of 18 October 2026; #123 comment 6245862523), with Jim Caton (operator, 18 October
  2026). The manifest schema gains `precision.exceptions`.

### Known risks

- **Reasoning off is not yet verified at Crusoe.** Gemma 4 has a configurable thinking mode. No preflight has shown
  that Crusoe honours `reasoning: {"enabled": false}` (0 reasoning tokens); DeepInfra did not honour it for
  qwen3-14b. Crusoe has no `reasoning_reporting` row, so a missing reasoning-token count halts the run (fail-closed).
  A capped preflight at core and t0 is needed before any paid run.
- **Capacity.** Kevin's exploratory screen recorded 176 refused attempts at Crusoe over twelve hours at one call at a
  time; the snapshot's one-day uptime was 97.6%.

## [0.2.1] - 2026-10-13

The release Experiment 1's final runs pin (T5-1, D32). Paid runs stay refused until the T5-1 approval artifact exists.

### Added

- **The v15 market in five more languages, and as a Wasm module** (plan items T4-1 to T4-7; decisions D5, D6, D10):
  `ports/c/cda_v15`, `ports/cpp/cda_v15`, `ports/rust/cda_v15` (also built for `wasm32-wasip1` and run by wasmtime),
  `ports/julia/cda_v15` and `ports/endojs/cda_v15` (plain Node, or SES `lockdown()` with an explicit `--ses`). Each
  reimplements CPython's generator (`docs/specs/rng-cpython-mt19937.spec.md`) and the v15 market
  (`docs/specs/cda-v15.spec.md`) with no third-party dependency. Each reproduces Experiment 1's control record: all
  44,000 control runs at draw level, the 132 saved streams by replay, and every generator vector
  (`experiments/harness/evidence/cda_v15_port_*_2026-10-13.json`).
- **Cross-port conformance** (plan item T4-8; decision D11): the batch protocol `conformance/PROTOCOL.md`, the port
  registry `conformance/ports.json`, the harness `experiments/harness/cda_v15_port_conformance.py` (with a Python
  reference), and `.github/workflows/conformance.yml`, which checks every port on pull requests (a fast subset) and
  nightly (the full record).
- The v15 specification clarifies the order of effects in a trade (§5.1), makes the draw order and IEEE evaluation
  normative for ZIP (§6.3), and allows one shared GD history (§6.4). All five ports raised these points.
- **The shared LLM gateway** (plan item T4-9; decision D25): `serve/llm_gateway.py`, one Python process on a
  Unix-domain socket that speaks the client protocol v1 (`docs/specs/gateway-client-protocol.md`). It meets the server
  conditions of `@security`'s placement review: a 0700 directory and a 0600 socket with no TCP listener; peer
  credentials checked and audited; the closed request shape; per-session `PersistentCapabilityManager`s with one
  attenuated `ModelAccess` per agent and durable revocation; a request record synced to the journal before every call;
  replay sessions with no backend; no sealed backend in a CI run; every LLM10 limit set explicitly; keys loaded only
  through `serve/secrets_providers.py`. Entry point `python -m serve.llm_gateway serve --config <file>`. Operator
  guide: `docs/operator/gateway-0.2.md`. Tests: `tests/test_llm_gateway.py`. Not packaged (it runs from a checkout,
  like the rest of `serve/`). Its configuration's closed shape and loader are `serve/gateway_config.py`; the
  configuration file must be owned by the gateway's uid and not group- or other-writable.
- `augment.sealed.is_ci_run()` (was the private `_ci`): whether the environment marks a CI run.
- `serve.store.PersistentPolicyStore` takes `check_same_thread` (default unchanged), so the threaded gateway can share
  one connection behind its own lock.

### Added (T5-1: the paid-path gate and run custody; Experiment 1's amendment is a draft for Kevin's and John's approval, D26)
- **The 0.2 paid-path gate:** `identity.require_paid_v02` reads the declared commit, wheel SHA-256 and approval from
  Experiment 1's configuration; it refuses unless the committed approval artifact matches, and the installed wheel and
  the recomputed identity verify. `require_verified_v02` takes `declared_commit`, `declared_wheel_sha256` and
  `installed` (checking direct_url.json `archive_info.hashes.sha256` through `check_wheel_hash`). `llm_runner.require_verified`
  routes the paid path to it when the 0.2 driver is bound; the 0.1 check is unchanged.
- `production.science_module` maps a module name through the bound simulation's `SCIENCE_MODULES` (the 0.2 driver's
  `screen02` and `diagnostics02`).
- Experiment 1 (not part of the package): the draft configuration `experiment1_v16.json` and the 0.2 science scripts;
  `spec/AMENDMENT-T5-1-0.2.0-draft.md`. Paid runs stay refused until the amendment is approved and its artifact
  committed. The wheel `v0.2.0` predates this wiring, so the final runs need the release that contains it.
- **Paid market runs take endowment custody:** `client_for(...).for_run` builds an `EndowedClient` with the per-trader
  budget the configuration declares (`llm.trader_budget_paid`, read by `llm_runner.run_trader_budget`) when the bound
  driver declares `CUSTODY = 'endowment'`; `Coordinator.run_task` uses it. Before this, the production factory built a
  client-custody `MediatedClient`, which the 0.2 driver refuses. Screens and diagnostics keep the factory's client.
- `require_paid_v02` refuses an interpreter other than the configuration's `harness.python` (T5-1-a).

## [0.2.0] - 2026-10-13

0.2 is the release AgenticCapital's Experiment 1 moves to before its final runs (decision D21). 0.1 (`v0.1.0` =
`281a8de`, the code behind the experiment's existing record) is maintained on `release/0.1`. The work was sequenced by
the integration plan (`Projects/AgenticCapital/integration/baseagent-integration-plan-2026-10-12/PLAN.md`); every item
below has its own pull request with its reviews and evidence.

### Highlights
- **One v15 market, specified and reproduced.** `docs/specs/cda-v15.spec.md` specifies Experiment 1's market. Test
  vectors are pinned in `docs/specs/cda-v15-vectors/`, and the random-number generator is specified in
  `docs/specs/rng-cpython-mt19937.spec.md` (T1-6, T1-7).
- **`baseagent.markets.cda` reproduces Experiment 1's control record** exactly: all 44,000 control runs at draw level
  and all 132 saved streams by replay (`experiments/harness/cda_v15_conformance.py`; T2-1 to T2-3, T2-10).
- **Experiment 1's 0.2 driver** (`Projects/AgenticCapital/experiment1/sim/ac_sim02.py`; T3-1) runs on that market,
  without the four 0.1 workarounds. It passes the replay oracle (44,000 runs, 132 streams), and its scripted LLM runs
  match v0.1.0's (15 journals and 1,756 prompts identical). It runs from a checkout or from a hash-pinned installed
  wheel (T3-2). Paid runs on it stay refused until the final runs are re-pinned (T5-1).

### Added
- **The v15 event stream:** `CDAMarketModel(..., recorder=...)` (kevin_cda), `baseagent.markets.cda.v15` (T2-3).
- **Experiment 1's prompt inputs as granted, read-only views:** treatments `exp1:A` and `exp1:B` in
  `baseagent.markets.cda.information`; `exp1_prompt` renders from the views only (T2-4).
- **Endowment custody of model handles:** `baseagent.production.decider.endowment_custody` and `EndowedClient`. A finite
  per-trader budget is required (or an opt-out is recorded), the handles are revocable, and journal-before-call is kept.
  `ModelAccess.charge` can only lower a budget (T2-5).
- **The decision protocol's no-substitution mode:** `request_choice(..., on_unusable=NO_QUOTE)` and the public, total
  `classify_reply` (T2-6).
- `baseagent.mutation.mutate_boolean`: the framework imports no model (T2-7).
- **A documented API for the double-auction pathway** (plan item T2-8; `docs/specs/baseagent-api-0.2.request.md`).
  Each surface below is public as `STABILITY.md` lists it:
  - `baseagent.markets`: the market, packaged. `baseagent.markets.zi_traders` (was `models/zi_traders.py`) and
    `baseagent.markets.cda` (was `models/cda/`): `CDAMarketModel`, the strategies, institutions, information views,
    `exp1_prompt` and the v15 market `v15`. Behaviour is unchanged: the 132 saved v15 streams and the draw-level
    conformance check reproduce.
  - `baseagent.production`: Experiment 1's production layer, packaged (was `experiments/agenticcapital_production/`):
    the decider, `MediatedClient` and endowment custody, journal-before-call, the code identity and the conformance
    gate. `identity.PRODUCTION_DIR` is now `baseagent/production`, and `identity.HARNESS_FILES` also hashes the moved
    market, the alias shims and `baseagent/_alias.py`.
  - `augment.__all__` gains the decision protocol: `llm_choice`, `Choice`, `request_choice`, `request_value`,
    `classify_reply`, `parse_index`, `parse_int_in_range`, `encode_choices`, `tally_decisions`, `SUBSTITUTE` and
    `NO_QUOTE` (both modes documented).
  - `augment.sealed`: the sealed-backend recipe (`freeze_profile`, `profile_sha256`, `sealed_backend`,
    `check_manifest`, `assert_session`) and `ScriptedBackend` for tests. `sealed_backend` refuses a network backend in
    a CI run. The backends' internals (`augment.backends.*`) stay not covered.
  - `augment.gateway_client` and `docs/specs/gateway-client-protocol.md`: the shared gateway's client protocol v1
    (Unix-domain socket, decision D25; a closed request shape of `session`, `aid`, `oid`, `ps`, `prompt`) and its
    Python client. The gateway itself is plan item T4-9.
- **Experiment 1's 0.2 driver on an installed baseAgent** (plan item T3-2; `docs/operator/install-0.2.md`). The driver
  imports packaged names only and chooses its framework with `EXP1_FRAMEWORK` (`checkout` or `installed`). Its code
  identity, computed from the installed files, equals a checkout's at the same commit. The commit comes from
  `direct_url.json` (`vcs_info.commit_id`) or from `baseagent/_commit_stamp.txt`, which `git archive` fills in
  (`.gitattributes` export-subst). Every framework file must match RECORD. Editable installs are refused. `setup.py`
  ships byte-identical copies of the uniformity manifest and its policy pin as `baseagent/production/_harness/`, and
  `exp1_prompt.render_prompt` takes `path`. Checked end to end by `experiments/harness/t32_installed_identity.py` and
  `tests/test_installed_02.py`. Paid runs on the 0.2 driver stay refused until T5-1.
- Tests: `tests/test_api_02.py` (each surface, the PEP 420 guard, the old paths as aliases, the tutorial's imports
  against this file's names) and `tests/test_gateway_client.py` (against a fake in-process server).

- **Tools and evidence:**
  - the replay oracle `experiments/harness/exp1_replay_oracle.py` (T0-3);
  - the trace exporter `exp1_trace_export.py` (T1-3);
  - `cda_v15_conformance.py`, `t25_custody_equivalence.py`, `t31_driver_acceptance.py` and
    `t32_installed_identity.py`, with evidence in `experiments/harness/evidence/`.
- **CI:** `.github/workflows/tests.yml`. It runs pytest on Python 3.11 and 3.12 and the DAG checks, and guards that
  release/0.1's pinned files are unchanged from v0.1.0. Dependencies install from a hash-locked
  `.github/ci-requirements.txt` (T0-4).
- **Graphs:** `figures/dags/`, a fail-closed toolkit of auditable architecture and model graphs, with a gallery. The
  integration graph is a regression check (T0-5).
- **Documentation:**
  - `docs/tutorials/zi-vs-llm-on-baseagent.md` and `docs/glossary.md` (T1-5);
  - `docs/migration-0.1-to-0.2.md`, with deprecations (T2-9);
  - `docs/operator/install-0.2.md` (T3-2);
  - `augment/README.md` on custody and the no-substitution mode (T1-2);
  - the API request `docs/specs/baseagent-api-0.2.request.md` (T1-9);
  - the gateway security review `docs/reviews/llm-gateway-placement-2026-10-12.security-review.md` (T1-8; D25: a
    Unix-domain socket).

### Changed
- `baseagent.__version__` is `0.2.0` (`0.2.0.dev0` during development).
- The old checkout paths `models.zi_traders`, `models.cda.*` and `experiments.agenticcapital_production.*` are now
  aliases that resolve to the packaged modules themselves (the same objects, never a second copy;
  `baseagent/_alias.py`). They are not in the wheel. `models/` still has no `__init__.py` (PEP 420): a 0.1 nested
  clone's `models.zi_traders` still resolves to the clone. New code should import the packaged names.
- The tutorial's Route B (`docs/tutorials/zi-vs-llm-on-baseagent.md`) imports `baseagent.markets.cda`.

- The two 0.1 pin guards (`tests/test_harness_pin_guard.py`, `tests/test_failure_labels.py`) apply on the 0.1 line
  only. On 0.2, pinned files may change (D21), and release/0.1 keeps the guards in CI.

### Deprecated
- The 0.1 workarounds are deprecated in 0.2, still work, and are removed no earlier than 0.3: the constructor rebuild,
  the class swap, private fill and settle reads, and direct book writes (`docs/migration-0.1-to-0.2.md`). The old
  checkout import paths are deprecated aliases on the same schedule.

## [0.1.0] - 2026-10-01

**What 0.1.0 names.** The annotated tag `v0.1.0` is commit `281a8de`, the same commit as `harness-a12-v5`, the code
behind Experiment 1's record (its pilot, screens and control runs). The version string alone does not name a code tree:
`harness-a12-v1` (`06fdbc7`) predates `_version.py`, and `harness-a12-v2` to `harness-a12-v5` all report `0.1.0`
though their code differs. Name a 0.1 tree by its commit, or by Experiment 1's code identity, never by the version string.

**The commits Experiment 1 pinned** (tags; Experiment 1's configuration version at each):

| Tag | Commit | Date | Experiment 1 configuration |
|---|---|---|---|
| `harness-a12-v1` | `06fdbc7` | 2026-09-29 | v11 |
| `harness-a12-v2` | `c748d41` | 2026-10-02 | v12 |
| `harness-a12-v3` | `8778721` | 2026-10-05 | v13 |
| `harness-a12-v4` | `f3e034f` | 2026-10-05 | v14 |
| `harness-a12-v5` | `281a8de` | 2026-10-06 | v15 (= `v0.1.0`) |


### Added
- `pyproject.toml`: the `baseagent` distribution, packaging `baseagent` and `augment` (with `augment.backends`)
  and their data (the JSON Schemas and the frozen endpoint snapshots). No runtime dependencies; a `dev` extra
  (pytest, build, jsonschema). Classifier `Private :: Do Not Upload`. `pip install -e .`, as the install guides
  say, now works.
- `baseagent/_version.py`: the single source of the version, read by `pyproject.toml` and `baseagent/__init__.py`.
- `baseagent/errors.py`: `BaseAgentError`, `SchemaError`, `CheckInputError`.
- `baseagent/schemas/`: `trace.schema.json`, `check-report.schema.json`, `llm-uniformity-manifest.schema.json`
  (Draft 2020-12).
- `baseagent/checks/`: `CheckFinding`, `CheckReport`, `verdict_for`, and the runners
  `python -m baseagent.checks.manifest`, `.trace` and `.drift` (outside SemVer).
- `STABILITY.md`, this changelog, and `tests/test_api_lite.py`.

### Changed
- `baseagent.__version__` is `0.1.0` (was `0.0.1-reference`).
- `docs/macos-installation-protocol.md` and `docs/lima-vm-agentic-protocol.md`: the install commands now work and
  say what is installed (`models/`, `experiments/` and `serve/` stay in the checkout).
