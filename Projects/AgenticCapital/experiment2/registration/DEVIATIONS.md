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

---

## Deviation 7: The spend ledger is read incrementally; blocks 54–65 are abandoned and 66–224 run as a separate plan

- **Date recorded:** 2026-12-16, before the restart. The time of the stop and the final list of abandoned blocks are added after it.
- **Why:** before every model call the spend ledger re-read its whole file, which took about 6.5 seconds of processor time per call and held all 48 workers to about 540 calls an hour. At that pace the battery would not finish within the approved month.
- **The change:** `baseagent/production/spend.py` now reads only the lines added since its last read. It reads the whole file again if the file was replaced or has shrunk, and refuses a malformed line as before.
  - Earlier wheel: `13a9a71b639dd947ab36e28cef1ad6ffa22e3d95c7d3b759e5e813d98a42b89d`.
  - New wheel: `7c97c966bde3da161630282685af3616ae0cf823f8a802a55916c2344320c9eb`.
  - Besides `spend.py`, the two wheels differ only in their own list of file hashes (`RECORD`). The new wheel is v1.3.0 plus this one file, and still names the v1.3.0 commit.
  - The source is `baseagent/production/spend.py` in the commit that adds this entry, byte for byte the wheel's copy.
- **Tests before the change (asked for by the PI):** with 8 processes writing at once, the old and the new ledger allowed the same number of reservations before the cap in all six cases tried, and in 400 decisions made one at a time they never differed. These include runs whose names overlap: the ledger counts `LC-0-M`'s spend towards `LC-0`'s cap as well, and the change keeps that. A first version of the change did not; it was found in review and never ran in Experiment 2.
- **The PI's approval (16 December 2026)** covers the ledger change and asked for it after blocks 54–57 had finished, so that no block runs on two versions of the wheel. After 44 hours those blocks had finished 101 of their 240 trading periods, and waiting would not give a clean boundary, because when a run ends its worker starts one in a later block.
- **The PI's ruling on the stop (X19), 16 December 2026:** the PI ruled in writing that Experiment 2 may be stopped now and restarted on the changed ledger, on the plan below: blocks 66–224, 159 blocks, plan `1273201d…`. This replaces the PI's earlier condition to pause after blocks 54–57. The ruling has two conditions:
  - Blocks 54–65 are abandoned and not rerun, and 213–224 replace them under D4-03, so that no block runs on both versions.
  - The partial records of the abandoned blocks are kept, labelled as abandoned.
- **The stop:** the run will be stopped with blocks 54–65 open. All 12 will then be abandoned and not rerun, so no block runs on two versions of the wheel.
- **Records of the abandoned blocks:** nothing is deleted. Their journals and the ledger stay where they were written, with a sha256 list made at the stop. `abandoned-blocks.json`, beside the journals, names each block and labels it abandoned. The analysis does not use these blocks.
- **Replacement blocks:** 213–224 replace 54–65 one for one, numbered after the plan's last block, as the registration provides now that the PI has ruled on the resume (D4-03). Their seeds follow from their numbers by the registered rule.
- **What was known at the decision:** only timing and the counts of calls, periods and finished runs. No outcome was read.
- **The new plan:** blocks 66–224, 159 blocks as before. `plan_sha256` `1273201d58265909cc9436e9e6ee44bf643393f71aca0885e60d48197d963da9`, `shape_sha256` `ce59a769857bdfb1c2dce847da7b6c6bdda24e848ecf851b85c626d8cdc53795`.
  - Worst case $5,203.59 and code-enforced ceiling $6,169.20, both unchanged.
  - The earlier plans' committed spend still counts towards the $6,790.00 cap. The restart script adds it to the new ceiling and refuses if the total is higher.
- **What does not change:** the simulation code, model, prompts, cards, sampling, per-run caps, concurrency, Python version, server and key.
- **Calls run faster from here,** by roughly ten times. Provider error rates are watched after the restart, and a noticeable rise is reported to the PI before anything else is changed (the PI's condition 4).
- **Join:** the analysis joins three plans: 1–12 and 25–28 of `504a97a2…`, any closed block of `d71aa900…`, and `1273201d…`. The script takes any number of plans.

---

## Deviation 8: Plan 3 OOM Stop (Blocks 90–101 Abandoned), `retain_traces=False` Memory Fix, and Plan 4 (`blocks 102–236`)

- **Date of stop:** 2026-12-18 04:34:17 UTC
- **Date recorded:** 2026-12-26
- **PI approval:** Approved by Kevin Vallier (PI) on 25 December 2026 in response to the 24 December 2026 OOM report.
- **Cause:** Linux OOM killer terminated the Plan 3 (`1273201d5826…`) runner on the `3.8 GiB` droplet (`exit status 247`, `anon-rss: 3.61 GB`, `0 B` swap) after `14.1` hours and `24` completed blocks (`66–89`; `393,745` settled calls, `0.176%` provider error rate, `0` refusals, `0` breaches, `$70.90` settled / `$70.94` committed; cumulative `40/175` complete blocks, `$150.95` committed vs. `$6,790.00` cap). `run_blocks()` retained full in-memory `events` and `prompts` (~8–9 MB/run) after every run finished even though `.jsonl` journals are already flushed line-by-line.
- **Abandoned blocks (12):** `blocks 90–101` (`90–99` partial, `100–101` schedule-only), checksummed (`before-memory-fix.sha256`, 442 files), preserved unchanged, and labelled abandoned (`abandoned-blocks-plan3.json`); not rerun and count for no family.
- **Memory-release fix (`exp2/plan4-retain-traces`):** 10-line change in `Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py` adding `retain_traces=False` to `confirmatory_run()`. Clears in-memory `events` and `prompts` only after each LLM run finishes and after `control_matches_twin()` in `close(b)`. Deterministic equivalence test (`ctrl=obedient`) confirmed all `13` written files are byte-for-byte identical (`retain_traces=True` vs. `False`, excl. wall/latency timestamps) while freeing all completed `events`/`prompts` in RAM. Wheel (`7c97c966bde3da161630282685af3616ae0cf823f8a802a55916c2344320c9eb`), `spend.py`, model (`openai/gpt-6-luna`), prompts, cards, seeds, caps, and journal format are unchanged.
- **Plan 4 replacement schedule (D4-03):** Replaces `90–101` 1-for-1 with `225–236`, running **`blocks 102–236`** (`135` blocks = `1,620` LLM runs; `16 + 24 + 135 = 175` complete blocks total).
  - `plan_sha256`: **`2e444543721d0a27db922d119695022fffbc1dc0f1a8b690fc9f39d5ebe6c21c`** (reproduced inside pinned `baseagent-exp2:1.3.0-ledger` at `public/main` `3f866d52`, `simulation_code` `e85c684e523aecf7f7cfa4790bf9ca8edb4b38a8c90ff5cbca3bcaa2efc0df08`; corrects the pre-edit `a0c9d4d0…` recorded in PR #27)
  - `shape_sha256`: `7af6f097ae6c17866f36f7dc68256f709107da281ee054bfbea8989148ebed6c`
  - Worst case: `$4,418.14`; code-enforced ceiling: `$5,238.00` (`$5,238.00 + $150.95 = $5,388.95 <= $6,790.00` battery cap).
  - `@security` clearance row: `2026-12-26T13:25:00Z` (`PASS`, superseding `2026-12-26T05:30:00Z`).
- **Pause & endpoint rules:** Pause (>24 hours since 18 Dec 04:34 UTC) flagged for registered drift analysis (D5-06 / D5-07); D5-08 endpoint check required before live launch.

---

## Deviation 9: Plan 4 OpenRouter `openai` Endpoint Outage (Blocks 102–153 Abandoned) and Plan 5 (`blocks 154–288`)

- **Date of outage & stop:** 2026-12-27 (stopped cleanly at `13:17:40 UTC` after `10.01` hours)
- **Date recorded:** 2026-12-27
- **PI approval:** Approved by Kevin Vallier (PI) on 27 December 2026 (Option A1) with 5 conditions.
- **Cause:** During the overnight Plan 4 (`2e444543721d…`) run, OpenRouter's pinned `openai` endpoint for `openai/gpt-6-luna-20260922` went down (`status: -5`, `uptime_last_30m: 0%`), while the server API key remained healthy (`$906.94` remaining of `$1,000`). Because Experiment 2 pins `openai` with `allow_fallbacks: false`, calls returned `BackendError` (`backend-unavailable`): `132,853` ok calls, `5,345` errors (`3.868%` error rate, exceeding Condition 4's `2.0%` threshold), `$17.87` settled in Plan 4 (`$168.82` cumulative battery spend vs. `$6,790.00` cap). `retain_traces=False` prevented any OOM (peak RAM `1.534 GiB / 3.824 GiB`).
- **Abandoned blocks (52):** `blocks 102–153` (`106` runs ended, `0` blocks closed), checksummed (`before-plan5-20261227.sha256`, `584` files), preserved untouched, and labelled abandoned (`abandoned-blocks-plan4.json`); not rerun and count for no family so no block spans the outage.
- **Plan 5 replacement schedule (D4-03):** Replaces `102–153` 1-for-1 with `237–288`, running **`blocks 154–288`** (`135` blocks = `1,620` LLM runs; joins `16` blocks from Plan 1 + `24` blocks from Plan 3 = `175` complete blocks total).
  - `plan_sha256`: **`ca690c3185d720ba5d8b89b4aff2d7959a36466711de07f9df979bf3016549c8`**
  - `shape_sha256`: `2e355527b1ddb327530b8b877c605d86a8fd69b2551ba684ad8adc94cd84257a`
  - `simulation_code`: `45ef7d298d5ed4a494d2b89eccd69c01e6dbbdf119c8fd45a132c31111cdc21d` (unchanged from Plan 4)
  - Wheel SHA-256: `7c97c966bde3da161630282685af3616ae0cf823f8a802a55916c2344320c9eb` (unchanged)
  - Worst case: `$4,418.14`; code-enforced ceiling: `$5,238.00` (`$5,238.00 + $168.82 = $5,406.82 <= $6,790.00` battery cap).
  - `@security` clearance row: `2026-12-27T23:30:00Z` (`PASS`).
- **What does not change:** Only the block numbers change (`154–288`). Model snapshot (`openai/gpt-6-luna-20260922`), pinned endpoint (`openai`), prompts, cards, seed rule, per-run caps, concurrency, wheel, simulation code, and journal format are unchanged from Plan 4.
- **Operational guardrails & pause:** Pause flagged for registered drift analysis (D5-06 / D5-07). Per PI Condition 1, live launch waits until `tag: openai` holds `status=0` and `100%` uptime for several hours. Per PI Condition 4, a 5-minute automated local-to-server watchdog (`auto_stop=true`) stops the container cleanly if error rate passes `2.0%` or `tag: openai` degrades, without switching endpoints.


---

## Deviation 10: Plan 5 OpenRouter Account Credits Exhausted (`HTTP 402`, Blocks 203–214 Abandoned) and Plan 6 (`blocks 215–300`)

- **Date of stop:** 2026-12-28 (credits exhausted at `21:05 UTC`; container stopped cleanly at `23:14 UTC` after `20.0` clean hours)
- **Date recorded:** 2026-12-28
- **PI approval:** Approved by Kevin Vallier (PI) on 28 December 2026 (`$500` OpenRouter account credit added at ~19:50 EST) with 5 conditions.
- **Cause (explicitly NOT an `openai` outage):** During Plan 5 (`ca690c3185d7…`), the pinned `openai` endpoint ran cleanly for `20.0` hours (`00:57–21:00 UTC`), closing **`49` blocks (`154–202`; cumulative `89/175` complete blocks)** at **`0.0048%` provider error rate** (`704,976` ok / `34` errors), flat RAM (`1.25–1.57 GiB / 3.824 GiB`, confirming `retain_traces=False`), and `$113.12` settled (`$281.94` cumulative battery spend vs. `$6,790.00` cap). At `21:05 UTC`, the **OpenRouter account's prepaid credit balance reached `$0.00`** (`HTTP 402: Insufficient credits`, `limit_source: openrouter_credits`), even though the server API key's per-key limit still showed `$793.82` remaining. Because the `v1.3.0` OpenRouter adapter mapped `HTTP 402` to `BackendError`, the stop was initially investigated as a provider error until a pre-launch probe revealed `HTTP 402`.
- **Abandoned blocks (12):** `blocks 203–214` (in-flight at `21:05 UTC`), checksummed (`plan5-stop-20261228.sha256`), preserved untouched, and labelled abandoned under D4-03; not rerun and count for no family.
- **Condition 3 observability fixes (pre-launch):**
  - Watchdog (`scripts/operator/server_watchdog.py`) now polls `https://openrouter.ai/api/v1/credits` for the account-wide prepaid balance (warn `< $50`, critical/stop-eligible `< $15`) and flags any `InsufficientCreditsError` journal entry as stop-eligible `CRITICAL`.
  - Runner (`Projects/AgenticCapital/experiment2/sim/ac_sim_exp2.py`, `_wrap_402_client`) now reports OpenRouter `HTTP 402` as its own exception class (`InsufficientCreditsError`) rather than generic `BackendError`. Zero change to normal `HTTP 200` execution, model snapshot, provider (`openai`), prompts, seeds, caps, concurrency, reasoning setting, `retain_traces=False`, wheel, or journal records.
- **Plan 6 replacement schedule (D4-03):** Replaces `203–214` 1-for-1 with `289–300`, running **`blocks 215–300`** (`86` blocks = `1,032` LLM runs; joins `16` blocks from Plan 1 + `24` blocks from Plan 3 + `49` blocks from Plan 5 = `175` complete blocks total, all on the single pinned `openai` provider).
  - `plan_sha256`: **`ce1687300a1c583d330d467c1762681f51a66d25f8992df2653efbc26c45e105`** (reproduced inside pinned `baseagent-exp2:1.3.0-ledger` at `public/main` `a15226a6`; supersedes checkout-computed `27bbd957…` from PR #31)
  - `shape_sha256`: `f5a5686a75289930c51368add0afa393ce5b4424c888fa00c965a85f278ec68b`
  - `simulation_code`: `f38860fc532ba0355488514464f9407633f87885a479e1cce586ef853774240c`
  - Wheel SHA-256: `7c97c966bde3da161630282685af3616ae0cf823f8a802a55916c2344320c9eb` (unchanged)
  - Worst case: **`$2,814.52`** (`<= $2,815.00`, PI Condition 4); code-enforced ceiling: `$3,336.80` (`$3,336.80 + $281.94 = $3,618.74 <= $6,790.00` battery cap).
  - `@security` clearance row: `2026-12-29T03:45:00Z` (`PASS`, updating `2026-12-29T02:50:00Z` to installed-container `plan_sha256` `ce168730…`).
