# Experiment 2 Registration Deviations Log

This file records post-freeze deviations and sequence departures for Experiment 2 beside `REGISTRATION_SPEC_DRAFT.md` (which remains untouched so the frozen `shape_sha256` and `plan_sha256` stand, per PI ruling of 7 December 2026).

---

## Deviation 1: X9 Card-Screen Execution Order

- **Date recorded:** 2026-12-07
- **Item:** X9 report-only card screen (`experiments/exp2/card_screen.py`)
- **Registered sequence:** After the battery freeze (`EP5`, 2026-11-28) and before the planning pilot (`X15`).
- **Actual sequence:** The planning pilot (`X15`, `blocks 1-10`) ran on 29–30 November 2026 prior to X9. The X9 card screen (`plan_sha256` `0d872c5f7ade59f8b8fd21e2b4dbb810cf79eed97c10568dbe0c0c0c52972140`) ran live on 6 December 2026 on `origin/main` (`d806c8a1`) before the confirmatory battery (`blocks 1-175`).
- **X9 outcome (report-only, D3-01):** 240/240 replies completed; `$0.0414` settled cost (vs `$0.2091` worst-case / `$0.50` cap); 0 reasoning-off breaches across all 160 `none` calls (`157/160` usable, 98.1%; `69/80` `medium` usable, 86.25%; 24 transient `BackendError` retries); no blocking finding.
- **PI confirmation:** Confirmed by Kevin Vallier (PI) in his D26 approval of 7 December 2026 (`Projects/AgenticCapital/integration/reply-from-kevin-2026-12-07-exp2-confirmatory-d26.md`), directing that this departure be logged beside the registration without modifying `REGISTRATION_SPEC_DRAFT.md`.

---


Deviations 2–4 record the three stops of the confirmatory plan `504a97a227219a745d6818420de172ec1f2449a4fa891d573d0d28ad7a20bd60` (blocks 1–175, v1.3.0 wheel). They are reconstructed from the block folders' creation times and the operator launch log. Only the third stop wrote a `summary.json`. The first two processes ended without one, so their cause is recorded as an unrecorded process end; the operator reports laptop disconnects. Abandoned blocks are not rerun and count for no family. Complete at the third stop: blocks 1–12 and 25–28 (16 blocks).

---

## Deviation 2: Stop 1, blocks 13–24 abandoned

- **Date recorded:** 2026-12-11. **Invocation started:** 2026-12-08 00:51 UTC. **Last block activity:** 2026-12-08 14:05 EST.
- **Cause:** the process ended without a summary (local disconnect).
- **Abandoned:** blocks 13–24 (12). Replaced under Deviation 5.

---

## Deviation 3: Stop 2, blocks 29–41 abandoned

- **Date recorded:** 2026-12-11. **Invocation started:** 2026-12-08 23:04 UTC. **Last block activity:** 2026-12-09 18:58 EST.
- **Cause:** the process ended without a summary (local disconnect).
- **Abandoned:** blocks 29–41 (13). Replaced under Deviation 5.

---

## Deviation 4: Stop 3, blocks 42–53 abandoned (full stop)

- **Date recorded:** 2026-12-11. **Invocation started:** 2026-12-10 06:04 UTC. **Halt:** 2026-12-10 19:10 EST, at `49/LC-V`.
- **Cause:** `identity.require_confirmatory_exp2` halted the run because the v1.4.0 history rewrite left the run's commit `a2f3ec99` off `origin/main`. There was no breach and no cap hit (`breaches: []`, `capped: false`).
- **Stop digest:** the sha256 of `journals/504a97a22721/summary.json` is `a24190ea66cce33795d6b70c5b81eb370e51a736bf32a3fc0b92831f1abe20d5`.
- **Abandoned:** blocks 42–53 (12). Replaced under Deviation 5.
- Two later launches (2026-12-11 13:50Z and 14:14Z) were refused by the prior-stop gate, as designed, and ran no block.
- **Pause (D5-06, D5-07):** the run is paused from 2026-12-10 19:10 EST until the resume. The PI gave his word to resume past 24 hours. The pause is flagged for the drift analysis.

---

## Deviation 5: Replacement blocks 176–212, run as a separate plan of blocks 54–212 (D4-03, X19)

- **Date recorded:** 2026-12-12.
- **Rulings:**
  - On 11 December 2026 the PI ruled under D4-03 section 9 to replace the 37 abandoned blocks (13–24, 29–53) with blocks 176–212.
  - On 12 December 2026 he approved option A (`Projects-private/AgenticCapital/integration/reply-from-kevin-2026-12-12-exp2-option-a-and-server.md`).
- **What runs is the registered plan.** The blocks that run, and their seeds, are those of the registered design: the 16 complete blocks of `504a97a2…` plus blocks 54–212.
- **Why a separate plan:** blocks 54–212 run as a separate plan only so that the code enforces the cap. The confirmatory ledger is scoped to the plan hash, so a separate plan gets a fresh ledger whose code-enforced ceiling covers only the remaining blocks.
  - `plan_sha256` `d71aa9000e1317012f32a63f18628e999f5c3c7f497db553c294206fb469fc8b`, `shape_sha256` `45ed8193b044a594d1c7684636191a18605a17e9af9cd41216f1a5afed44304c`, computed on the pinned v1.3.0 wheel.
  - Code-enforced ceiling: $6,169.20 (worst case $5,203.59).
  - With the $67.06 committed under `504a97a2…`, the total is at most $6,236.26, inside the $6,790.00 cap.
- **Prior-stop check:** the new plan's journal folder holds no stop, so the runner's own prior-stop gate cannot see Deviation 4. To carry that check, `plan/EXP2-APPROVED.json` records `resume_after_stop` = `a24190ea66cce33795d6b70c5b81eb370e51a736bf32a3fc0b92831f1abe20d5` with the new hash, under its own `@security` row.
- **Join:** `summary.json` counts only the blocks of one invocation. The analysis therefore joins this plan's journals with blocks 1–12 and 25–28 of `504a97a2…` using `experiments/exp2/join_confirmatory.py`. The script was tested on statuses only (D9) and committed before the first live call, at commit `3af170a610f8d134eb804ccef21e1bc34acf0dfb` (tests `tests/test_exp2_join_confirmatory.py`; on the stopped plan it reproduces Deviations 2–4: closed 1–12 and 25–28, abandoned 13–24 and 29–53).
- **Spend reconciled with the account (the PI's item 1(d)), 2026-12-12:**
  - **Ledger:** $67.0094 settled and $0.0541 unsettled, so $67.0636 committed.
  - **Account:** OpenRouter reports $60.10 of usage this week on the simulation key (`.env`; the runner never reads the shell environment, so the operator's separate Goose key is in neither figure).
  - **Cause of the difference:** the ledger books a call at its reservation (its worst-case cost) when OpenRouter returns no cost. That happened for 7,946 of 355,871 settled calls, together $7.31. The 347,925 calls booked at their reported cost sum to $59.70, which matches the account's $60.10 to within $0.41, within rounding of a weekly figure that OpenRouter does not itemise.
  - The ledger therefore overstates actual spend by about $7. The code-enforced cap counts the larger, ledger figure, so the ceiling holds either way.
- **Withdrawn hash:** an earlier draft gave `d669c7b6…` for this plan. That hash was not computed on the pinned wheel and is wrong; it is withdrawn, as is the PI's acceptance of it. The alternative considered, a single plan of blocks 1–212 (`b7580b77…`), was not chosen.
- **Endpoint check (D5-08), 2026-12-11:** `check_snapshot_drift.py --pinned openai/gpt-6-luna` found 0 blocking drifts (frozen 2026-11-03; pinned endpoint `openai`) and five advisory changes on unpinned providers. The resume is not refused.

---

## Deviation 6: The resume runs on a DigitalOcean droplet, not the operator's laptop

- **Date recorded:** 2026-12-12, before any run on the server; completed 2026-12-14 after state handover and `@security` PASS.
- **Ruling:** on 12 December 2026 the PI approved a DigitalOcean Basic `s-2vcpu-4gb` droplet in NYC3 at $24.00 a month for the rest of Experiment 2 (one month; more needs his separate approval). The reason is that stops 1 and 2 (Deviations 2–3) were laptop disconnects.
- **What changes:** only the host.
  - The plan, wheel (`13a9a71b…`), Python (3.12.7), journals and ledger are the same.
  - The run uses a container built from `python:3.12.7-slim` pinned by digest. The container holds only pip 24.2 and the hash-pinned wheel; a full clone of the repository at the approved commit is mounted into it.
  - The ledger and journals are moved, not copied: the laptop's copy is set aside after an sha256 comparison of every file, so only one ledger accrues spend.
- **Launcher:** the registration's mains-power and sleep requirements (§12 item 3, §13 item 1) are laptop checks. In server mode (`EXP2_HOST=server`, commit `3b10aa4186fb65220906ee03efb00cf9798eab46`), the launcher replaces them with a check that the host is a DigitalOcean VM. It also refuses unless the dry run prints the approved `plan_sha256` `d71aa900…`. Every other gate is unchanged.
- **The PI's conditions:**
  - (a) The server has its own OpenRouter key, not a copy of the laptop's, with a credit limit of at most $6,722.94. The hand-over script checks the limit with OpenRouter and refuses the laptop key.
  - (b) No automatic restart: the container runs with `--rm --restart=no`, with no supervisor. After a full stop, the runner's prior-stop gate also refuses until the PI rules, because the approval's `resume_after_stop` names only Deviation 4's digest.
  - (c) This entry is the record.
- **Reviews:** `@security` CONDITIONAL PASS on the launcher change and server kit (row `2026-12-12T11:30:00Z`; its key-handling fixes (1)–(2) are applied in the kit); `@code-hygiene` CONDITIONAL PASS (its header and docstring fixes are applied).
- **Server dry run, 2026-12-12 (the PI's request):**
  - **Droplet:** `baseagent-exp2`, `s-2vcpu-4gb`, NYC3, created 2026-12-12. Its SSH host key was pinned after the operator compared fingerprints in the DigitalOcean web console.
  - **Image:** `baseagent-exp2:1.3.0`, built on the droplet from `python:3.12.7-slim@sha256:60d9996b6a8a3689d36db740b49f4327be3be09a21122bd02fb8895abb38b50d` (multi-platform index). The wheel was installed with its hash checked; `pip freeze` shows only `baseagent @ …#sha256=13a9a71b…` and `pip==24.2`, and Python is 3.12.7.
  - **Checkout:** a full clone at `c84c93b2fc5e513f0e116e25b0f7f3898fdbb633` (the merge of PR #5), confirmed to be on `origin/main`.
  - **Dry run in the container:** `shape_sha256 45ed8193b044a594d1c7684636191a18605a17e9af9cd41216f1a5afed44304c`, `plan_sha256 d71aa9000e1317012f32a63f18628e999f5c3c7f497db553c294206fb469fc8b`. No key was read and no call made. The host reports `DigitalOcean`.
  - It reproduces the approved plan.
- **Launcher fix found by the server check run, 2026-12-12:** the first server-mode check run stopped, failing closed, because the container's `awk` (mawk 1.3.4) does not support `{64}`, so the launcher could not read the plan hash. The same run showed that `/bin/ps` was missing, so the launcher's process-scan guard had silently passed; its lock-file guard still held. Commit `1863749fd8278904d135b018755cb3e95fb2ab4b` reads the hash with `grep -E` and makes the launcher refuse when `/bin/ps` is missing. The image now installs `procps`. No key was read and no call made.
- **procps removed, 2026-12-12:** the Rule S-10 check found that Debian bookworm's `procps` (2:4.0.2-3) carries CVE-2023-4016, a `ps` heap overflow that Debian leaves unfixed in bookworm ("Minor issue", no DSA). By the operator's decision the image no longer installs `procps`, and on Linux the launcher builds its process list from `/proc/<pid>/cmdline`; macOS keeps its own BSD `ps`. The new list was checked in the runner image on the droplet: a stand-in `exp2_confirmatory.py` process was detected, and nothing was found once it stopped. The change is commit `326b16246d75aa6ce5e519dcee9ff4aaebb9e298`; it also refuses to start if `/proc` is mounted with `hidepid` or `subset=pid`, which would hide other users' processes. The runner container's `/proc` has neither. The plan, the design and the caps are unchanged.
- **Hand-over completed, 2026-12-14T00:17Z:**
  - The PI's distinct server OpenRouter key was verified against OpenRouter (credit limit `$1,000 <= $6,722.94`, distinct from the laptop key) and written to the droplet's gitignored `.env` (mode `0600`).
  - The hash-pinned wheel (`13a9a71b…`), ledger, and journals (`summary.json` stop digest `a24190ea…`) were transferred and sha256-verified on the droplet; the laptop copy was moved aside (`tmp/exp2-confirmatory.handed-to-server-20261214T0017Z`) so only the droplet's ledger accrues spend.
  - `@security` verified all conditions of `2026-12-12T10:40:23Z` and recorded full `PASS` row `2026-12-14T01:00:00Z` in `references/security-decisions.log.csv`; `EXP2-APPROVED.json` `security_row` is repointed to `2026-12-14T01:00:00Z`.
