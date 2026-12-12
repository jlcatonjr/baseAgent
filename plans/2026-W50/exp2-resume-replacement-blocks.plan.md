# Plan: resume the Experiment 2 confirmatory battery (replacement blocks 176–212) on a dedicated server

- **Date:** 2026-12-11, revised the same day after the `@adversarial` and `@conflict-auditor` audits.
- **Branch:** `records/exp2-resume-replacement-blocks-2026-12-11`, off `origin/main` `d899bcee`.
- **Basis:** the PI's ruling of 11 December 2026:
  1. resume under X19;
  2. replacement blocks under D4-03;
  3. log every stop;
  4. check the endpoint (D5-08);
  5. send the server cost before renting.

## Facts established

All hashes come from dry runs on the pinned v1.3.0 wheel (`13a9a71b…`), with no key read. The plan hash is the same across checkouts.

- **Stopped plan, blocks 1–175:** `504a97a2…` (reproduced).
- **Option A, blocks 54–212:** `d71aa900…`. Cap total $6,169.20; worst case $5,203.59.
- **Option B, blocks 1–212:** `b7580b77…`. Cap total $8,225.60; worst case $6,938.12.
- **Keyed to the plan hash:** the journal folder and the spend-ledger scope (`plan_sha256[:12]`).
- **Option B's journals:** the stopped plan's journals were copied, byte-identical, to `journals/b7580b770597/`, so B skips blocks 1–53 and its stop gate checks `resume_after_stop`. Under A the new folder is empty and that gate is never exercised.
- **Spend under `504a97a22721`:**
  - $67.0094 settled;
  - 57 reservations never settled, at most $0.0541;
  - **$67.06 committed** in all.
  - **Reconciled with OpenRouter (12 Dec):** the account shows $60.10 this week. The difference is 7,946 calls with no reported cost, booked at their reservation ($7.31). The 347,925 costed calls sum to $59.70, within $0.41 of the account (rounding of a weekly figure).
- **Endpoint check:** 0 blocking drifts.
- **Stops:** three, abandoning blocks 13–24, 29–41 and 42–53. Complete: 1–12 and 25–28.
- **Summaries count one invocation only.** `summary.json`'s `complete` and `comparison_blocks` count only the blocks run in that invocation. No code joins blocks across invocations or plans, so both options need a join script before launch.
- **Mains power is not registered.** The mains-power and sleep checks belong only to the launcher (`run-exp2-confirmatory.sh`). A cloud VM or container has no `Mains` supply, so a reviewed server mode is needed. `REGISTRATION_SPEC_DRAFT.md` must not be edited, because it is hashed into the plan (`_gate_files`).
- **Container test (local, 2026-12-11):** the image (python:3.12.7-slim digest `sha256:60d9996b…`, pip 24.2, the wheel only) reproduces `d71aa900…` and `504a97a2…` from a full clone of `63b0a186` when the container runs as the clone's owner. From a git worktree mount the code identity's `harness_head` is `None` and the hash differs (`2986d480…`), so the server must use a full clone and `--user` matching its owner.
- **The approved environment** is Python 3.12.7, pip 24.2, and the wheel installed from a `#sha256=` URL (which records `archive_info.hashes`), with no other dependencies.

## Steps (see the steps CSV)

1. Dry runs, endpoint check, journal copy, Deviation 2 draft: done.
2. **Join script.** It reads the closed blocks from one or more journal folders, refuses duplicates and abandoned blocks, and computes `complete` and `comparison_blocks` per family exactly as `_family_complete` does. It is tested on the 16 complete blocks, reading statuses only and no outcomes (D9). It must be committed before launch.
3. **Launcher server mode.** This is a reviewed PR to `scripts/operator/run-exp2-confirmatory.sh`. With `EXP2_HOST=server`, the mains check is replaced by a check that the machine is a cloud VM (DMI vendor `DigitalOcean`). Every other gate stays. It needs `@security` and `@code-hygiene` review and does not touch the simulation code, the wheel or the plan hash.
4. **Server kit.** Changes from the first draft:
   - a pinned container: `python:3.12.7-slim`, pinned by digest, pip 24.2, and the wheel installed with `--no-deps` from its `#sha256` URL;
   - the stop digest checked by the script, not just printed;
   - only the OpenRouter key copied, never the whole `.env`;
   - the host key pinned from the DigitalOcean console, not trusted on first use;
   - no `curl | sh`;
   - after the push, the laptop side disabled (its ledger and `.env` moved aside), so only one ledger accrues;
   - a scheduled mirror back to the laptop;
   - the server checks out the pinned commit after the approval merges, and repeats the dry run there, before launch.
5. **Letter to the PI.** He chooses A or B, knowing the stop-gate and wording trade-offs and that both need the join. He approves the droplet. He is told about the server-mode change, the committed $67.06, and that OpenRouter's billing will be reconciled against the ledger.
6. **After the PI rules:**
   - record that plan's `plan_sha256` and `resume_after_stop` in `EXP2-APPROVED.json`;
   - add the `@security` row;
   - finalize Deviation 2 and log the server move;
   - the operator merges, provisions, pushes state, and launches.
