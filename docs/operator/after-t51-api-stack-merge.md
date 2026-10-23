# Operator checklist: merging the API stack after T5-1 (#214 to #217)

For Jim, once Kevin's T5-1 simulations have finished. Until then, merge nothing in this stack: #215 and #216 change
the Python package (`baseagent/`), and merging means a re-pin that would interrupt the runs.

## 0. Before you start

- [ ] Kevin confirms T5-1 is finished (his own message, not a status inferred from files).
- [ ] The T5-1 session has committed or cleared its own rows in `references/security-decisions.log.csv`. The main
      checkout held 58 uncommitted T5-1 rows on 2026-10-23; they are that session's, not this stack's. A merge while
      they are uncommitted will conflict in that file.

## 1. The route: merge commits, no rebase

All four PRs target `main` (retargeted 2026-10-23, so each has CI on its whole change) and stay drafts until merge
day. They merge with merge commits, in order, so no head is rewritten and nothing is force-pushed. The scripts below
live in `tmp/operator/` (gitignored, as the phase-t scripts are); run each as `/bin/bash -p <script>` in your own
terminal. `CHECK_ONLY=1` runs every check and stops before the first change.

| Step | Script | What it does |
|---|---|---|
| 1 | `api-stack-1-preflight.sh` | Read-only. Heads as cleared; PRs open, on `main`, CI green, mergeable; the scan; the main checkout's state. |
| 2 | `api-stack-2-sync-and-sign.sh` | Asks you to confirm T5-1 is finished. In a temporary worktree: merges `origin/main` into #217 (the security log is the only conflict allowed, resolved as main's rows then the stack's), appends your HMAC-signed clearance row (`scripts/append_signed_decision.py --ledger references/security-decisions.log.csv`, key from the Keychain for that one command), pushes #217 (no force). |
| 3 | `api-stack-3-merge.sh <sha>` | Takes the #217 head @security re-affirmed after step 2 and merges #217 only at exactly that head. Checks each PR's head and the tree check (the cleared tree plus `main`; the log only gains rows; it does not re-scan), re-runs each PR's CI after `main` moves and counts only the new runs, shows the rows #217 adds to the log, then merges 214, 215, 216, 217 with merge commits. Every merge prompt is asked; none is auto-answered. |
| 4 | `api-stack-4-wasm-rebuild.sh` | Only in a clean main checkout at `origin/main`: checks the toolchain, runs the freshness check, rebuilds each stale record from a fixed list of commands (wasmtime last), re-checks. |

Between steps 2 and 3, @security re-affirms the clearance at the new #217 head (the agent session runs the
preflight and asks @security; nothing for you to do).

Before step 2: Kevin confirms T5-1 is finished, and the T5-1 session's own security-log rows are committed on `main`.

## 2. After the merge

- [ ] Step 4's script, until every record is FRESH and only `endojs-probe` (built by hand) is UNTRACKED.
- [ ] No re-pin for Kevin (decided 2026-10-23): Experiment 1 stays on its hash-pinned 0.2.x wheel, which this merge does
      not change.
- [ ] Before the repository goes public: meet row 380's conditions (3a)-(3d) for the first Pages deploy (it runs
      automatically on the first push to `main` once the repository is public); set Pages source "GitHub Actions"
      (Settings -> Pages); then run `node tests/e2e/api_site_e2e.mjs --public` on the built site.
