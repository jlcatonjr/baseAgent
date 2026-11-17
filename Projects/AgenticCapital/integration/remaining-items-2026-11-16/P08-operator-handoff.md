# P08 operator handoff: shared-checkout housekeeping (2026-W47)

*2026-11-17 · prepared for Jim · plan: `P08-shared-checkout-housekeeping.md` (v3, defaults P08-Q1..Q6) · @security
CONDITIONAL PASS row `2026-11-16T21:40:01Z` (six conditions, all implemented)*

## Files (gitignored, in the shared checkout)

| file | sha256 (as prepared) |
|---|---|
| `tmp/operator/housekeeping-shared-checkout-2026-W47.sh` | `b6011b5c467ba3fa856ca5ed6ecb34c0921c62376f2bfe629c4ada6747ee38c7` |
| `tmp/operator/housekeeping-2026-W47.decisions.tsv` | `a096af9f3b4c9641e37d77d38fb711e6fb20fad8fc608be169854700dae8f047` |

The decisions file needs two edits from Jim before it is bound, because the plan says no agent writes `remove`:
1. Change each worktree row's `remove-proposed` to `remove` (the sha256 after only this edit is
   `a18959d6dabc7f1961ab11d5828d9c12c5238297dcf6ce463c4b5b4152860231`).
2. Set `ack` to `yes` on the eight Phase C rows once their owners confirm. Or leave them `pending` and run with
   `SKIP_FF=1`, which does the worktrees and leaves out the fast-forward.

Then the @security binding row (scope `housekeeping-shared-checkout-2026-W47`, on `origin/dev/main`, P08-Q4) must
contain `script_sha256=<hex> tsv_sha256=<hex>` for the final files. `CHECK_ONLY=1` prints both values and the exact
text to bind. A real run stops without that row.

## Commands (run them in your own terminal; the script refuses to run in an agent session)

```bash
CHECK_ONLY=1 /bin/bash -p "$HOME/githubrepositories/baseAgent/tmp/operator/housekeeping-shared-checkout-2026-W47.sh"
ASSUME_YES=1 /bin/bash -p "$HOME/githubrepositories/baseAgent/tmp/operator/housekeeping-shared-checkout-2026-W47.sh"
```

Optional additions, set for one command only: `HK_SCRIPT_SHA256=… HK_TSV_SHA256=…` to cross-check the hashes, and
`SKIP_FF=1`. `ASSUME_YES` answers only the non-destructive prompts (backups, bundles, the wt-kevin3 lock). These steps
each need a typed answer at `/dev/tty`:
- the fast-forward (`fast-forward`);
- each worktree removal (its basename);
- the prune (`prune 4`).

## What it does

- **A. Checks.** Each check fails closed, and CHECK_ONLY changes no ref, stash, worktree entry or index.
  - The fetch goes over SSH (BatchMode) into a private alternates repository.
  - The clearance rows and hashes are verified.
  - The checkout's dirty set must equal the decided set, and each file's blob must equal the decided blob.
  - It checks for any dirty or ignored file the fast-forward would overwrite.
  - Each worktree is checked: lsof (cwd and open files), locked, clean, merged into `origin/main` or
    `origin/dev/main`, nothing changed in the last 24 h, and `status --ignored`. Ignored content is aborted if it
    looks like a secret or its count changed.
  - Alignment worktrees are excluded.
  - `prune --dry-run` must equal the decided set.
- **B. Copies.** It copies every decided file to `tmp/operator/backups/housekeeping-<UTC>/`, except the D9 file, which
  it never reads. Each copy is sha256-checked. It also bundles `rehearsal/agentteams-rc17` and `35a263c4`.
- **C. Fast-forward.**
  - It stashes STATUS.md and bibliography.bib as one new stash (no stash is dropped or popped).
  - It restores `00-topic…`, which is byte-identical upstream.
  - It moves four untracked files into the backup folder; none is deleted.
  - Then it runs `merge --ff-only`.
- **D. Worktrees.** It copies each worktree's ignored files, then runs `git worktree remove` (never `--force`). It
  locks `wt-kevin3`, then prunes the other 4 entries.
- **E. Report.** It writes a branch report and deletes nothing.

Sandbox rehearsal (a synthetic disposable repository with mirrored paths): 35 of 35 checks pass. They include:
- a planted `.env`, and ignored content against a `none` row: both aborted;
- a mismatched prune set: aborted;
- an edited script, an edited TSV, and wrong environment hashes: refused;
- a live process: the worktree is skipped;
- an alignment branch: excluded;
- pending acks, and a declined typed confirmation: the run stops;
- the full run: main equals origin/main, status shows only the kept paths, the old stashes are intact, and the
  backups and bundles verify (a bundle restore was tested).

## Inventory, 2026-11-17 (read-only; differences from the plan)

- Local `main` is `eb915ed7`, 368 commits behind `origin/main` `3dc542cb`, as in the plan. `origin/dev/main` is
  `a0c6567f`.
- The dirty files are the same 15 as in the plan, with the same hashes. There are 4 stashes.
- **New finding:** the ignored `serve/deploy/linux-e2e/Cargo.lock` would be overwritten by the fast-forward. It is
  byte-identical upstream. The script copies it first and refuses to continue if it differs.
- **Worktrees: 66, against 60 in the plan.**
  - Seven are new and active, and none of them is listed: `w0-p01`, `w0-p02a`, `w0-p05`, `w0-p06`, `w0-p08`,
    `w0-p10b` and `vulnscan-mirror`.
  - There are 40 removal candidates, against 39 in the plan. All are clean, merged into `origin/main`, untouched for
    more than 24 h, and used by no process. Their ignored content totals about 223 MB, and all of it is copied.
- Live processes: 13 have their cwd in the root checkout (20 in the plan). Others are in `w0-p05` and `w0-p06`. None
  is in any candidate.
- **Prunable: the same 5.** Their admin names are `wt` (ba8b), `wt1` (at110), `wt-align-trial`, `wt-codex` and
  `wt-kevin3`.
  - `35a263c4` is held by no ref. P08-Q6 keeps it, so `wt-kevin3` is **locked** and the prune leaves it.
  - `at110/wt` and `ba8b/wt` still have directories, without their `.git` files, in another session's
    `/private/tmp`. The prune leaves those directories alone.
- Branches: 85 local, 51 merged into `origin/main`, 34 not.

## Amendments to the decisions file (2026-11-17)

The operator's CHECK_ONLY runs stopped twice, failing closed, on state that other sessions created after the
decisions were recorded. Each amendment adds one line to `tmp/operator/housekeeping-2026-W47.decisions.tsv`. The
script is unchanged (sha256 `b6011b5c…`).

1. **A `keep` row for `workSummaries/daily/2026-11-17.md`.** This is an untracked daily summary that the
   toolchain-v1.1.8 session wrote at 16:19. It stays in place. The new tsv sha256 is `7ef33c5d…`, bound by the
   `@security` row `2026-11-17T21:37:32Z`.
2. **A `prune` row for the worktree entry `fu3probe`.** Its gitdir was in another session's scratchpad, which has
   since been cleared. Its HEAD `133e4205` (the #354 merge) is on `origin/main`. The operator confirmed it in the
   session on 2026-11-17, under P08-Q3(a); that decision had covered five entries, and this is a sixth. The new tsv
   sha256 is `45cd4e8ef71b55ac69e29cf5e809dab5b299b7c3a8c7879fd7e15797c3548982`, bound by the `@security` row of the
   same date (second amendment).
