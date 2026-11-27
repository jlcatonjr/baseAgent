#!/bin/bash -p
# OPERATOR-ONLY: resume an Experiment 2 paid run paused by exp2-pause.sh (E2-15; the operator, 27 Nov 2026).
#
# What it does.
#   1. It reads the pinned model's slug, and the sha256 of the frozen endpoint snapshot the run uses, from the run's
#      own PAUSE.status (the runner writes both); it refuses if either is absent (@abm-methodology-expert F7). This
#      checkout's snapshot for that slug must have the same sha256, so the check below is the run's own.
#   2. It runs this checkout's snapshot drift check on that slug, `experiments/harness/check_snapshot_drift.py --pinned
#      <slug>` (abm F3): one unauthenticated GET of https://openrouter.ai/api/v1/models/<slug>/endpoints (no key, no
#      redirects, a timeout; no spend), compared with the pinned endpoint of the frozen snapshot.
#        * exit 0 (no blocking drift): PAUSE is removed, and the runner's runs go on from exactly where they waited
#          (within about a second);
#        * exit 1 (a blocking field of the pinned endpoint changed): it prints
#          "REFUSED: the pinned endpoint changed since the snapshot; resume needs the PI's word", keeps PAUSE and exits
#          1. RESUME_ACCEPT_DRIFT=1 is the operator's override, and means the PI has ruled: it is printed loudly, the
#          override and the drift report are written into PAUSE (the runner records them with the resume in
#          pauses.jsonl and the summary), and only then is PAUSE removed;
#        * any other exit (the fetch or the check failed): it waits 10 s and tries again; Ctrl-C stops it, and PAUSE
#          stays.
#
# Usage (from your own terminal, never an agent session):
#   [RESUME_ACCEPT_DRIFT=1] /bin/bash -p scripts/operator/exp2-resume.sh <journals folder>
#   <journals folder> is the run's own, under this repository's main checkout, as for exp2-pause.sh; it is resolved
#   with `pwd -P` first, and a symlinked folder, and any other folder, is refused.
#   EXP2_PYTHON: the interpreter that runs the drift check (default: python3 on your PATH), run with -I. Use the one the
#   runs use (the repository's .venv), since the check imports the harness's backend module.
#   EXP2_RESUME_RETRY_S (default 10 s) and EXP2_RESUME_SETTLE_S (default 3 s, more than the runner's 1 s poll):
#   leave them unset (the tests set them lower).
#
# Security. It reads no key and never opens .env; the check sends no Authorization header. It writes only PAUSE (with
# the override) and removes only PAUSE.
[[ $- == *p* ]] || { printf 'STOP: run it as /bin/bash -p <path>\n' >&2; exit 1; }
set -euo pipefail
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
[[ -z "${CLAUDECODE:-}${CLAUDE_CODE_ENTRYPOINT:-}${CODEX_SANDBOX:-}" ]] || die "run this in your own terminal, not an agent session"
[[ -t 0 && -t 1 ]] || die "run this from a terminal (stdin and stdout)"

PY="${EXP2_PYTHON:-$(command -v python3 || true)}"
[[ -n "$PY" ]] || die "no python3 (set EXP2_PYTHON to the absolute path of an interpreter)"
[[ "$PY" == /* ]] || die "EXP2_PYTHON must be an absolute path, not '${PY}'"
[[ -x "$PY" ]] || die "$PY is not executable"
ACCEPT="${RESUME_ACCEPT_DRIFT:-}"
[[ "$ACCEPT" == "" || "$ACCEPT" == 1 ]] || die "RESUME_ACCEPT_DRIFT must be 1 or unset"
RETRY_S="${EXP2_RESUME_RETRY_S:-10}"   # the wait before checking again after a failed check (default 10 s)
SETTLE_S="${EXP2_RESUME_SETTLE_S:-3}"  # the wait for the runner to record an override before PAUSE goes (default 3 s)
for v in "$RETRY_S" "$SETTLE_S"; do
  [[ "$v" =~ ^[0-9]+([.][0-9]+)?$ ]] || die "EXP2_RESUME_RETRY_S and EXP2_RESUME_SETTLE_S must be numbers of seconds, not '${v}'"
done
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export GIT_TERMINAL_PROMPT=0

[[ $# -eq 1 ]] || die "usage: [RESUME_ACCEPT_DRIFT=1] /bin/bash -p $0 <journals folder>"
ARG="$1"

# ---- the run's journals folder, anchored at this repository's main checkout (@security F3) ----------------------
[[ -n "$ARG" ]] || die "the journals folder is empty"
[[ ! -L "$ARG" ]] || die "$ARG is a symlink, not a run's journals folder"
[[ -d "$ARG" ]] || die "$ARG is not a directory"
JD="$(cd "$ARG" && pwd -P)" || die "cannot resolve $ARG"
REPO="$(cd "$(/usr/bin/dirname "$0")/../.." && pwd -P)" || die "cannot resolve the repository root"
g() { /usr/bin/env GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null git -c core.hooksPath=/dev/null "$@"; }
COMMON="$(g -C "$REPO" rev-parse --path-format=absolute --git-common-dir)" || die "$REPO is not a git checkout"
MAIN="$(cd "$(/usr/bin/dirname "$COMMON")" && pwd -P)" || die "cannot resolve the main checkout"
[[ "$JD" =~ ^"$MAIN"/tmp/(exp2-planning-pilot|exp2-confirmatory)/journals/[0-9a-f]{12}$ ]] \
  || die "$JD is not a run's journals folder ($MAIN/tmp/exp2-planning-pilot/journals/<12 hex> or $MAIN/tmp/exp2-confirmatory/journals/<12 hex>)"

FLAG="$JD/PAUSE"
[[ ! -L "$FLAG" ]] || die "$FLAG is a symlink; remove it by hand and look into how it got there"
[[ -e "$FLAG" ]] || die "there is no PAUSE in $JD: the run is not paused"
[[ -f "$FLAG" ]] || die "$FLAG is not a regular file; remove it by hand"

# ---- the run's own slug and snapshot (abm F7) ----------------------------------------------------------------------
DRIFT="$REPO/experiments/harness/check_snapshot_drift.py"
[[ -f "$DRIFT" ]] || die "no snapshot drift check at $DRIFT"
SLUG="$("$PY" -I -c '
import hashlib, json, os, re, sys
jd, repo = sys.argv[1], sys.argv[2]
try:
    with open(os.path.join(jd, "PAUSE.status")) as f:
        s = json.load(f)
except (OSError, ValueError):
    sys.exit("no readable PAUSE.status in the journals folder: the run has not reported its model")
slug = s.get("slug") if isinstance(s, dict) else None
if not (isinstance(slug, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._:-]*", slug)
        and ".." not in slug):
    sys.exit("PAUSE.status names no model slug (%r)" % (slug,))
want = s.get("snapshot_sha256")
if not (isinstance(want, str) and re.fullmatch(r"[0-9a-f]{64}", want)):
    sys.exit("PAUSE.status names no snapshot sha256: the run did not report the snapshot it uses")
mine = os.path.join(repo, "augment", "backends", "snapshots", slug.replace("/", "__") + ".endpoints.json")
try:
    with open(mine, "rb") as f:
        have = hashlib.sha256(f.read()).hexdigest()
except OSError:
    sys.exit("this checkout has no snapshot for %s (%s)" % (slug, mine))
if have != want:
    sys.exit("the snapshot for %s in this checkout is not the one the run uses (%s, not %s): run exp2-resume.sh from "
             "the checkout of the run" % (slug, have[:12], want[:12]))
print(slug)
' "$JD" "$REPO")" || die "cannot take the model from the run's PAUSE.status (see above)"
echo "== resume $JD (model $SLUG)"
echo "   check: $DRIFT --pinned $SLUG (one unauthenticated GET, no key), retried every ${RETRY_S} s until it runs; Ctrl-C keeps PAUSE"

trap 'printf "\ninterrupted: PAUSE stays in place; the run stays paused\n"; exit 130' INT
n=1
while :; do
  rc=0; report="$("$PY" -I "$DRIFT" --pinned "$SLUG" 2>&1)" || rc=$?
  printf '%s\n' "$report"
  [[ "$rc" == 0 || "$rc" == 1 ]] && break
  printf 'attempt %d failed (the check exited %d); trying again in %s s (Ctrl-C to stop; PAUSE stays)\n' "$n" "$rc" "$RETRY_S"
  n=$((n + 1))
  /bin/sleep "$RETRY_S"
done
trap - INT

if [[ "$rc" == 1 ]]; then
  if [[ "$ACCEPT" != 1 ]]; then
    printf "REFUSED: the pinned endpoint changed since the snapshot; resume needs the PI's word\n"
    printf 'PAUSE stays in %s. Once the PI has ruled: RESUME_ACCEPT_DRIFT=1 /bin/bash -p %s %s\n' "$JD" "$0" "$JD"
    exit 1
  fi
  printf '\n!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!\n'
  printf '!!! RESUME_ACCEPT_DRIFT=1: resuming although the pinned endpoint changed since the snapshot.\n'
  printf '!!! This override means the PI has ruled. It is written into PAUSE and recorded with the resume.\n'
  printf '!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!\n\n'
  "$PY" -I -c '
import json, os, sys, tempfile, time
flag, report = sys.argv[1], sys.argv[2]
try:
    fd = os.open(flag, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        d = json.loads(os.read(fd, 4096).decode("utf-8"))
    finally:
        os.close(fd)
except (OSError, ValueError, UnicodeDecodeError):
    d = {}
d = d if isinstance(d, dict) else {}
d.update(resume_accept_drift=True, accepted_at=time.time(), drift=report[-1500:])
fd, tmp = tempfile.mkstemp(prefix=".PAUSE.", dir=os.path.dirname(flag))
try:
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(d, sort_keys=True)[:4000] + "\n")
    os.replace(tmp, flag)
except BaseException:
    os.unlink(tmp)
    raise
' "$FLAG" "$report" || die "cannot record the override in $FLAG; PAUSE stays"
  echo "the override is in PAUSE; waiting ${SETTLE_S} s so that the runner records it"
  /bin/sleep "$SETTLE_S"
fi
/bin/rm -f -- "$FLAG" || die "cannot remove $FLAG"
printf 'PAUSE removed from %s: the run resumes within about a second\n' "$JD"
