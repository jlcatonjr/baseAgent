#!/bin/bash -p
# OPERATOR-ONLY: run an approved Experiment 2 paid plan (X27 throughput probe, X15 planning pilot or an X10 battery
# plan) from a detached checkout of one stated commit: for X27 and X15 the commit the approval's plan was hashed on; for
# X10 the dev/main commit that carries the approval (see below).
#
# Why. The probe's and the pilot's plan hashes include the checkout's git HEAD (`identity.v02_head`, the code
# identity's `harness_head`), so the PI approves a plan_sha256 taken on one stated commit C. The approval file lands on
# origin/main afterwards, which moves main's HEAD. The operator's ruling (25 Nov 2026, picker): run from a detached
# checkout of exactly C, with the approval file copied in from origin/main and checked byte-identical. `v02_head`
# checks only the tracked, hashed paths (framework closure, driver, config, data files), so the untracked approval
# file does not change the hash; `_paid_pilot.check_approval` reads the local file and compares it byte-for-byte with
# `git show origin/main:<path>`.
#
# X10 (the operator's picker, 26 Nov 2026) differs. Its approval file, approvals/X10-comprehension.json, is TRACKED (an
# earlier plan's approval is in every commit since 20 Nov), so it cannot be copied in untracked. The battery plans
# do not hash the commit, but they hash the configuration, which only dev/main carries. So an X10 plan runs at the
# dev/main commit that synced its approval in from main: COMMIT must be on origin/dev/main, the approval must be
# tracked there and byte-identical to origin/main's, and the dry run there must print the approved plan_sha256.
# Each X10 plan gets its own worktree (run-X10-<sha12>-<plan sha12>), so one plan's calls file never meets another's.
#
# First-reply gate (the PI's condition on P-d, D5-01): an approval may carry `first_reply_max_completion_tokens`
# (a positive integer; only X10 supports it). The live runner then runs as a child, and the script watches its calls
# file; if the run's first recorded reply used more completion tokens than that, or its count is missing, the script
# stops the runner (SIGINT, then SIGTERM after 5 s, then SIGKILL after 5 more) and stops itself. The call in flight
# when it does may still be paid; the ledger holds it at its worst case. On a resume the gate re-checks the run's first
# reply (the calls file is appended to), so a run the gate stopped stays stopped here: going on needs the PI's word
# and a new approval.
#
# Usage (from your own terminal, never an agent session):
#   ITEM=X27|X15|X10 COMMIT=<40-hex> [CHECK_ONLY=1] [ASSUME_YES=1] /bin/bash -p scripts/operator/run-exp2-pinned.sh [args]
#   [args] go to the runner unchanged, for the dry run and the live run alike, e.g.
#     X27 (experiments/exp2/throughput_probe.py):                 --stages 8,16,24
#     X15 (Projects/AgenticCapital/experiment2/sim/exp2_pilot.py): --blocks 1-5 --sets 2   (--blocks is required)
#     X10 (experiments/exp2/comprehension_pilot.py):               --setting default          (--setting is required)
#   `--live` is refused in [args]: the script adds it, last, only after every check and the confirmation.
#   EXP2_PYTHON: the interpreter that runs the runner (default: python3 on your PATH). It is printed before use.
#
# Flow (every step fails closed, nothing is deleted):
#   1. a terminal on stdin and stdout; ITEM is X27, X15 or X10; COMMIT is a full 40-hex sha;
#   2. `git fetch origin`; COMMIT exists and is an ancestor of origin/dev/main or origin/main (X10: origin/dev/main);
#   3. the approval file exists on origin/main; its plan_sha256 (and any first-reply bound) is read and printed;
#   4. a detached worktree at ~/githubrepositories/baseAgent.worktrees/run-<ITEM>-<sha12> (X10: ...-<plan sha12>),
#      created only if absent; an existing one must be a worktree of this repository, detached at exactly COMMIT,
#      with no tracked change and no untracked, non-ignored file other than the approval copy;
#   5. X27, X15: the approval file must not be tracked at COMMIT; it is copied from origin/main (only if absent).
#      X10: it must be tracked at COMMIT. Either way the worktree's copy must be byte-identical (cmp) to origin/main's;
#   6. the runner's dry run in the worktree, with [args]; its printed plan_sha256 must equal the approval's;
#   7. CHECK_ONLY=1 stops here and prints the exact live command;
#   8. an existing <worktree>/.env must be a symlink whose readlink is <main>/.env, or the script refuses;
#      one confirmation; the runner reads the key from <worktree>/.env, so if that is absent and the main checkout has
#      a .env, a symlink to it is made (the script never opens .env; the runner reads it after its own gates);
#   9. exec the runner with --live in the worktree, EXP2_FRAMEWORK=checkout; under a first-reply gate, run it as a
#      watched child instead, as above.
#
# Conventions (.claude/CLAUDE.md, operator decision 2026-10-19): ASSUME_YES=1 answers the one y/N, prints
# `<question> [y/N] y (ASSUME_YES)` and appends it to the gitignored tmp/operator/assume-yes.log in the main checkout;
# set it per command, never export it. A terminal is still required (stdin, stdout and /dev/tty). An auto-answered
# prompt never replaces a @security clearance, a signed waiver, a HALT or the runner's own approval gates.
# There are no test-only overrides: the tests run this script against a temporary repository with a local bare origin
# and stub runners committed at the runners' paths, under a pseudo-terminal.
[[ $- == *p* ]] || { printf 'STOP: run it as /bin/bash -p <path>\n' >&2; exit 1; }
set -euo pipefail
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
[[ -z "${CLAUDECODE:-}${CLAUDE_CODE_ENTRYPOINT:-}${CODEX_SANDBOX:-}" ]] || die "run this in your own terminal, not an agent session"
[[ -t 0 && -t 1 ]] || die "run this from a terminal (stdin and stdout)"

ORIG_PATH="$PATH"
PY="${EXP2_PYTHON:-$(command -v python3 || true)}"
[[ -n "$PY" ]] || die "no python3 (set EXP2_PYTHON to the absolute path of the interpreter that runs the runners)"
[[ "$PY" == /* ]] || die "EXP2_PYTHON must be an absolute path, not '${PY}'"
[[ -x "$PY" ]] || die "$PY is not executable"
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export GIT_TERMINAL_PROMPT=0
export GIT_SSH_COMMAND="ssh -o BatchMode=yes -o StrictHostKeyChecking=yes"   # used only where the remote is SSH

ITEM="${ITEM:-}"; COMMIT="${COMMIT:-}"; ASSUME_YES="${ASSUME_YES:-}"; CHECK_ONLY="${CHECK_ONLY:-}"
[[ "$ASSUME_YES" == "" || "$ASSUME_YES" == 1 ]] || die "ASSUME_YES must be 1 or unset"
[[ "$CHECK_ONLY" == "" || "$CHECK_ONLY" == 1 ]] || die "CHECK_ONLY must be 1 or unset"
TRACKED=0; CALLS_DIR=""
case "$ITEM" in
  X27) APPROVAL=Projects/AgenticCapital/experiment2/approvals/X27-probe.json
       RUNNER=experiments/exp2/throughput_probe.py ;;
  X15) APPROVAL=Projects/AgenticCapital/experiment2/approvals/X15-planning-pilot.json
       RUNNER=Projects/AgenticCapital/experiment2/sim/exp2_pilot.py ;;
  X10) APPROVAL=Projects/AgenticCapital/experiment2/approvals/X10-comprehension.json
       RUNNER=experiments/exp2/comprehension_pilot.py
       TRACKED=1; CALLS_DIR=tmp/exp2-comprehension ;;   # comprehension_pilot.OUT_DIR, relative to the worktree
  *) die "ITEM must be X27, X15 or X10, not '${ITEM}'" ;;
esac
[[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]] || die "COMMIT must be a full 40-hex lowercase sha, not '${COMMIT}'"
for a in "$@"; do [[ "$a" != --live && "$a" != --live=* ]] || die "--live is added by this script; do not pass it"; done
SHA12="${COMMIT:0:12}"

REPO="$(cd "$(/usr/bin/dirname "$0")/../.." && pwd -P)" || die "cannot resolve the repository root"
# git with global and system config neutralised and hooks off (fetch keeps your config, for its credentials).
g() { /usr/bin/env GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null git -c core.hooksPath=/dev/null "$@"; }
COMMON="$(g -C "$REPO" rev-parse --path-format=absolute --git-common-dir)" || die "$REPO is not a git checkout"
MAIN="$(/usr/bin/dirname "$COMMON")"
AY_LOG="$MAIN/tmp/operator/assume-yes.log"   # gitignored
ay_log() { /bin/mkdir -p "$(/usr/bin/dirname "$AY_LOG")"; printf '%s\t%s\t%s\n' "$(/bin/date -u +%Y-%m-%dT%H:%M:%SZ)" "$(/usr/bin/basename "$0")" "$1" >> "$AY_LOG"; }
check_only_stop() { [[ "$CHECK_ONLY" != 1 ]] || { printf 'CHECK_ONLY: every check passed; stopping before: %s\n' "$1"; exit 0; }; }
ask() {
  local a
  if [[ "$ASSUME_YES" == 1 ]]; then printf '%s [y/N] y (ASSUME_YES)\n' "$1"; ay_log "$1"; return 0; fi
  read -r -p "$1 [y/N] " a || return 1; [[ "$a" == [yY] ]]
}
if [[ "$ASSUME_YES" == 1 && "$CHECK_ONLY" != 1 ]]; then
  { : < /dev/tty; } 2>/dev/null || die "ASSUME_YES still needs a controlling terminal (/dev/tty)"
  printf 'ASSUME_YES=1: the live-run prompt is answered y and logged to %s\n' "$AY_LOG"
fi

echo "== $ITEM at $COMMIT (repository $MAIN; python $PY)"

# ---- 2. the commit -------------------------------------------------------------------------------------------------
/usr/bin/env PATH="$ORIG_PATH" /usr/bin/git -C "$REPO" fetch --quiet origin || die "git fetch origin failed"   # your PATH, for credential helpers
g -C "$REPO" cat-file -e "${COMMIT}^{commit}" 2>/dev/null || die "commit $COMMIT is not in this repository after fetching origin"
if g -C "$REPO" merge-base --is-ancestor "$COMMIT" origin/dev/main 2>/dev/null; then ON=origin/dev/main
elif [[ "$TRACKED" == 1 ]]; then die "commit $COMMIT is not an ancestor of origin/dev/main (an $ITEM plan runs on dev/main)"
elif g -C "$REPO" merge-base --is-ancestor "$COMMIT" origin/main 2>/dev/null; then ON=origin/main
else die "commit $COMMIT is not an ancestor of origin/dev/main or origin/main"; fi
echo "commit $SHA12 is on $ON"

# ---- 3. the approval on origin/main --------------------------------------------------------------------------------
g -C "$REPO" cat-file -e "origin/main:$APPROVAL" 2>/dev/null || die "no approval on origin/main at $APPROVAL"
# One line: the plan_sha256 (or empty), a space, then the first-reply bound as "ok:<n>", "none" or "bad".
fields="$(g -C "$REPO" show "origin/main:$APPROVAL" | "$PY" -I -c '
import json, sys
a = json.load(sys.stdin)
v, f = a.get("plan_sha256"), a.get("first_reply_max_completion_tokens")
print((v if isinstance(v, str) and v and " " not in v else "-") + " "
      + ("none" if f is None else ("ok:%d" % f if type(f) is int and f > 0 else "bad")))')" \
  || die "the approval on origin/main is not readable JSON"
APPROVED="${fields%% *}"; FIRST_MAX="${fields#* }"
[[ "$APPROVED" =~ ^[0-9a-f]{64}$ ]] || die "the approval's plan_sha256 is missing or not 64 hex: '${APPROVED}'"
echo "approval $APPROVAL on origin/main: plan_sha256 $APPROVED"
[[ "$FIRST_MAX" != none ]] || FIRST_MAX=""
[[ "$FIRST_MAX" != bad ]] || die "the approval's first_reply_max_completion_tokens must be a positive integer"
FIRST_MAX="${FIRST_MAX#ok:}"
if [[ -n "$FIRST_MAX" ]]; then
  [[ -n "$CALLS_DIR" ]] || die "the approval sets first_reply_max_completion_tokens, which $ITEM does not support"
  echo "first-reply gate: the run stops if its first reply uses more than $FIRST_MAX completion tokens"
fi

# ---- 4. the detached worktree --------------------------------------------------------------------------------------
WT="$HOME/githubrepositories/baseAgent.worktrees/run-${ITEM}-${SHA12}"
[[ "$TRACKED" != 1 ]] || WT="${WT}-${APPROVED:0:12}"   # X10: one worktree per plan
if [[ -e "$WT" || -L "$WT" ]]; then
  [[ -d "$WT" && ! -L "$WT" ]] || die "$WT exists and is not a directory"
  wc="$(g -C "$WT" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" || die "$WT exists and is not a git worktree"
  [[ "$wc" == "$COMMON" ]] || die "$WT is a worktree of another repository ($wc)"
  [[ "$(g -C "$WT" rev-parse --show-toplevel)" == "$(cd "$WT" && pwd -P)" ]] || die "$WT is not a worktree root"
  if g -C "$WT" symbolic-ref -q HEAD >/dev/null; then die "$WT is on a branch, not detached at $COMMIT"; fi
  head="$(g -C "$WT" rev-parse HEAD)"
  [[ "$head" == "$COMMIT" ]] || die "$WT is at $head, not $COMMIT (it is never moved or deleted; use another or remove it yourself)"
  dirty="$(g -C "$WT" status --porcelain --untracked-files=no)"
  [[ -z "$dirty" ]] || die "$WT has tracked changes:
$dirty"
  # @security (CONDITIONAL PASS): an untracked module beside a runner would be imported without changing the plan
  # hash, so the only untracked, non-ignored file allowed in a reused worktree is the approval copy.
  stray="$(g -C "$WT" status --porcelain --untracked-files=all | /usr/bin/grep -vxF -- "?? $APPROVAL" || true)"
  [[ -z "$stray" ]] || die "$WT has untracked files besides the approval copy (they could be imported unhashed;
remove them yourself):
$stray"
  echo "worktree $WT exists, detached at $SHA12, clean"
else
  /bin/mkdir -p "$(/usr/bin/dirname "$WT")"
  g -C "$REPO" worktree add --quiet --detach "$WT" "$COMMIT" || die "git worktree add failed"
  echo "worktree $WT created, detached at $SHA12"
fi

# ---- 5. the approval copy ------------------------------------------------------------------------------------------
DST="$WT/$APPROVAL"
if [[ "$TRACKED" == 1 ]]; then
  g -C "$WT" ls-files --error-unmatch -- "$APPROVAL" >/dev/null 2>&1 \
    || die "$APPROVAL is not tracked at $SHA12: an $ITEM plan runs at the dev/main commit that synced its approval in"
elif g -C "$WT" ls-files --error-unmatch -- "$APPROVAL" >/dev/null 2>&1; then
  die "$APPROVAL is tracked at $SHA12: that commit already carries an approval file, so the copy from origin/main
would modify a tracked (hashed) path. The approval must land on main after the commit it hashes; check COMMIT."
fi
[[ ! -L "$DST" ]] || die "$DST is a symlink (refused)"
if [[ "$TRACKED" != 1 && ! -e "$DST" ]]; then
  /bin/mkdir -p "$(/usr/bin/dirname "$DST")"
  if ! { g -C "$REPO" show "origin/main:$APPROVAL" > "$DST.tmp.$$" && /bin/mv -f "$DST.tmp.$$" "$DST"; }; then
    /bin/rm -f -- "$DST.tmp.$$"; die "copying the approval failed"
  fi
  echo "approval copied from origin/main"
fi
if [[ "$TRACKED" == 1 ]]; then
  why="$APPROVAL at $SHA12 is not byte-identical to origin/main's (sync main into dev/main first; check COMMIT)"
else
  why="$DST is not byte-identical to origin/main:$APPROVAL (an older copy? remove it yourself and re-run)"
fi
/usr/bin/cmp -s "$DST" <(g -C "$REPO" show "origin/main:$APPROVAL") || die "$why"
echo "approval copy is byte-identical to origin/main"

# ---- 6. the dry run at COMMIT --------------------------------------------------------------------------------------
run_env=(/usr/bin/env -u PYTHONPATH PATH="$ORIG_PATH" EXP2_FRAMEWORK=checkout)
# The printed commands are shell-quoted (printf %q) so they can be copied as they stand.
DRY_CMD="cd $(printf %q "$WT") && EXP2_FRAMEWORK=checkout $(printf '%q ' "$PY" -E "$RUNNER" "$@")"
DRY_CMD="${DRY_CMD% }"
echo "dry run: $DRY_CMD"
rc=0; out="$(cd "$WT" && "${run_env[@]}" "$PY" -E "$RUNNER" "$@" 2>&1)" || rc=$?
printf '%s\n' "$out" | /usr/bin/sed 's/^/  | /'
[[ $rc -eq 0 ]] || die "the dry run failed (exit $rc)"
hashes="$(printf '%s\n' "$out" | /usr/bin/grep -E '^plan_sha256 [0-9a-f]{64}$' || true)"
[[ "$(printf '%s' "$hashes" | /usr/bin/grep -c . || true)" == 1 ]] || die "the dry run printed no single plan_sha256 line"
DRY="${hashes#plan_sha256 }"
if [[ "$DRY" != "$APPROVED" ]]; then
  die "plan_sha256 mismatch: the dry run at $SHA12 gives $DRY, the approval names $APPROVED (same args as approved?)"
fi
echo "plan_sha256 matches the approval: $DRY"

# ---- 7-9. the live run ---------------------------------------------------------------------------------------------
# The key link: an existing <WT>/.env must be our symlink to the main checkout's .env (@security, CONDITIONAL PASS).
if [[ -e "$WT/.env" || -L "$WT/.env" ]]; then
  [[ -L "$WT/.env" && "$(/usr/bin/readlink "$WT/.env")" == "$MAIN/.env" ]] \
    || die "$WT/.env exists and is not a symlink to $MAIN/.env (remove it yourself)"
fi
LIVE_CMD="$DRY_CMD --live"
check_only_stop "the live run: $LIVE_CMD"
ask "Run the live $ITEM plan ${APPROVED:0:12} at $SHA12 now?" || die "not confirmed; nothing run"
if [[ ! -e "$WT/.env" && ! -L "$WT/.env" && -f "$MAIN/.env" ]]; then
  /bin/ln -s "$MAIN/.env" "$WT/.env"
  echo "linked $WT/.env -> $MAIN/.env (not opened; the runner reads it after its gates)"
fi
echo "live: $LIVE_CMD"
cd "$WT"
[[ -n "$FIRST_MAX" ]] || exec "${run_env[@]}" "$PY" -E "$RUNNER" "$@" --live

# ---- the first-reply gate ------------------------------------------------------------------------------------------
CALLS="$WT/$CALLS_DIR/calls-${APPROVED:0:12}.jsonl"
first_tokens() {   # the first recorded reply's completion_tokens, or "missing"
  "$PY" -I -c '
import json, sys
with open(sys.argv[1]) as f:
    for line in f:
        if line.strip():
            if not line.endswith("\n"):
                print("partial"); break
            v = json.loads(line).get("completion_tokens")
            print(v if type(v) is int and v >= 0 else "missing"); break
    else:
        print("none")' "$CALLS"
}
# gate_state: "wait" (no complete first row yet), "ok <n>" (within the bound), or "stop <why>".
gate_state() {
  local t
  [[ -s "$CALLS" ]] || { echo wait; return; }
  t="$(first_tokens)" || t=missing
  case "$t" in
    none|partial|"") echo wait ;;
    *[!0-9]*) echo "stop the first reply's completion_tokens is missing ('$t')" ;;
    *) if (( t > FIRST_MAX )); then echo "stop the first reply used $t completion tokens, more than $FIRST_MAX"
       else echo "ok $t"; fi ;;
  esac
}
checked=""
# A resume: check the stored first reply BEFORE the runner starts (@security, condition 3).
st="$(gate_state)"
case "$st" in
  stop\ *) die "first-reply gate: ${st#stop }; nothing was run (going on needs the PI's word)" ;;
  ok\ *) echo "first-reply gate: the stored first reply used ${st#ok } completion tokens (<= $FIRST_MAX); the run resumes"
        checked=1 ;;
esac
exec 3<&0                                       # a background job's stdin is /dev/null; the runner needs the terminal
# Bash starts a background job with SIGINT ignored (no job control), and Python then installs no KeyboardInterrupt
# handler; the shim restores SIGINT's default disposition before exec'ing the runner, so SIGINT stops it.
"${run_env[@]}" "$PY" -I -c 'import os, signal, sys; signal.signal(signal.SIGINT, signal.SIG_DFL); os.execv(sys.argv[1], sys.argv[1:])' \
  "$PY" -E "$RUNNER" "$@" --live <&3 &
child=$!
trap 'kill -INT "$child" 2>/dev/null || true' INT TERM
# From here on a Ctrl-C reaches this script too (the runner shares its process group, and the trap forwards SIGINT).
# Under `set -e` a foreground command that SIGINT kills would end the script before it waits for the runner, and on
# Linux the runner then dies of SIGHUP instead of stopping cleanly; so every foreground command below that a Ctrl-C
# can interrupt (the poll sleeps and the gate_state substitution) carries `|| true` or a fallback.
gone() { ! kill -0 "$child" 2>/dev/null; }
stop_child() {     # SIGINT, then SIGTERM after 5 s, then SIGKILL after 5 more; returns once the child is gone
  local sig n
  for sig in INT TERM KILL; do
    kill -"$sig" "$child" 2>/dev/null || true
    for ((n = 0; n < 25; n++)); do gone && break; /bin/sleep 0.2 || true; done
    gone && break
  done
  wait "$child" 2>/dev/null || true
}
while [[ -z "$checked" ]]; do
  alive=1; gone && alive=0
  # A failed check is retried while the runner lives; once it has ended there is no next pass, so it stops (@security).
  if ! st="$(gate_state)"; then
    if [[ "$alive" == 1 ]]; then st="wait"; else st="stop the gate check failed after the runner ended"; fi
  fi
  case "$st" in
    stop\ *) stop_child; die "first-reply gate: ${st#stop }; the run was stopped (going on needs the PI's word)" ;;
    ok\ *) echo "first-reply gate: the first reply used ${st#ok } completion tokens (<= $FIRST_MAX); the run goes on"
          checked=1 ;;
  esac
  [[ -n "$checked" || "$alive" == 1 ]] || break
  /bin/sleep 0.2 || true
done
rc=0
while :; do                                     # a trapped signal interrupts `wait`; wait again until the child is gone
  if wait "$child"; then rc=0; else rc=$?; fi
  gone && break
done
[[ -n "$checked" ]] || printf 'first-reply gate: the runner ended (exit %s) before recording a reply\n' "$rc"
exit "$rc"
