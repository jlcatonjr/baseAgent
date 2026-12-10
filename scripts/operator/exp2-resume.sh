#!/bin/bash -p
# OPERATOR-ONLY: resume an Experiment 2 paid run paused by exp2-pause.sh (E2-15; the operator, 27 Nov 2026).
#
# What it does.
#   1. It reads the pinned model's slug, and the sha256 of the frozen endpoint snapshot the run uses, from the run's
#      own PAUSE.status (the runner writes both); it refuses if either is absent (@abm-methodology-expert F7). This
#      checkout's snapshot for that slug must have the same sha256, so the check below is the run's own.
#   2. The pause's length (from the earlier of PAUSE's "t", or its mtime when it names none, and PAUSE.status's
#      paused_since, so that rewriting PAUSE cannot shorten it) is compared with the run's
#      pi_word_after_hours, read from the run's own PAUSE.status (the runner reports it); only when the run reports none
#      is this checkout's configuration (llm.pause.pi_word_after_hours) read, and failing that 24 h (the PI, D5-06, 28
#      Nov 2026). A longer pause prints "REFUSED: the pause is longer than 24 hours; resume needs the PI's word" and
#      keeps PAUSE (exit 1, after the drift check below has still run and reported). RESUME_PI_RULED=1 is the operator's
#      override, and means the PI has ruled: it is printed loudly and written into PAUSE (the runner records it with
#      the resume in pauses.jsonl and the summary). The drift check runs either way, and its refusal stands on its own.
#   3. It runs this checkout's snapshot drift check on that slug, `experiments/harness/check_snapshot_drift.py --pinned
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
#   [RESUME_ACCEPT_DRIFT=1] [RESUME_PI_RULED=1] /bin/bash -p scripts/operator/exp2-resume.sh <journals folder>
#   <journals folder> is the run's own, under this repository's main checkout, as for exp2-pause.sh; it is resolved
#   with `pwd -P` first, and a symlinked folder, and any other folder, is refused.
#   EXP2_PYTHON: the interpreter that runs the drift check (default: python3 on your PATH), run with -I. Use the one the
#   runs use (the repository's .venv), since the check imports the harness's backend module.
#   EXP2_RESUME_RETRY_S (default 10 s) and EXP2_RESUME_SETTLE_S (default 3 s, more than the runner's 1 s poll):
#   leave them unset (the tests set them lower).
#
# Security. It reads no key and never opens .env; the check sends no Authorization header. It writes only PAUSE (with
# the overrides) and removes only PAUSE.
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
RULED="${RESUME_PI_RULED:-}"
[[ "$RULED" == "" || "$RULED" == 1 ]] || die "RESUME_PI_RULED must be 1 or unset"
RETRY_S="${EXP2_RESUME_RETRY_S:-10}"   # the wait before checking again after a failed check (default 10 s)
SETTLE_S="${EXP2_RESUME_SETTLE_S:-3}"  # the wait for the runner to record an override before PAUSE goes (default 3 s)
for v in "$RETRY_S" "$SETTLE_S"; do
  [[ "$v" =~ ^[0-9]+([.][0-9]+)?$ ]] || die "EXP2_RESUME_RETRY_S and EXP2_RESUME_SETTLE_S must be numbers of seconds, not '${v}'"
done
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export GIT_TERMINAL_PROMPT=0

[[ $# -eq 1 ]] || die "usage: [RESUME_ACCEPT_DRIFT=1] [RESUME_PI_RULED=1] /bin/bash -p $0 <journals folder>"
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

# ---- the pause's length against the run's pi_word_after_hours (the PI, D5-06) -------------------------------------
LEN="$("$PY" -I -c '
import json, os, sys, time
jd, repo = sys.argv[1], sys.argv[2]
flag = os.path.join(jd, "PAUSE")


def hours(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and 0 < v < float("inf")
try:
    with open(os.path.join(jd, "PAUSE.status")) as f:
        s = json.load(f)
except (OSError, ValueError):
    s = {}
s = s if isinstance(s, dict) else {}
if "pi_word_after_hours" in s:
    limit, src = s["pi_word_after_hours"], "the run\x27s PAUSE.status"
    if not hours(limit):
        sys.exit("PAUSE.status names a malformed pi_word_after_hours (%r)" % (limit,))
else:
    limit, src = 24, "the default"
    try:
        with open(os.path.join(repo, "Projects", "AgenticCapital", "experiment2", "config", "experiment2_v0.json")) as f:
            c = (json.load(f).get("llm") or {}).get("pause") or {}
    except (OSError, ValueError, AttributeError):
        c = {}
    if isinstance(c, dict) and "pi_word_after_hours" in c:
        limit, src = c["pi_word_after_hours"], "this checkout\x27s configuration"
        if not hours(limit):
            sys.exit("this checkout\x27s configuration names a malformed pi_word_after_hours (%r)" % (limit,))
t = None
try:
    fd = os.open(flag, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        d = json.loads(os.read(fd, 4096).decode("utf-8"))
    finally:
        os.close(fd)
    if isinstance(d, dict) and isinstance(d.get("t"), (int, float)) and not isinstance(d.get("t"), bool):
        t = float(d["t"])
except (OSError, ValueError, UnicodeDecodeError):
    pass
if t is None:
    t = os.lstat(flag).st_mtime
since = s.get("paused_since")                    # when the runner saw the pause: rewriting PAUSE cannot shorten it
if isinstance(since, (int, float)) and not isinstance(since, bool) and since == since and 0 < since < t:
    t = float(since)
length = time.time() - t
print("%d %s %.0f %s" % (length > float(limit) * 3600, "%g" % float(limit), length, src))
' "$JD" "$REPO")" || die "cannot measure the pause (see above)"
read -r OVER LIMIT_H LEN_S LIMIT_SRC <<< "$LEN"
printf "   the pause has lasted %s s; the PI's word is needed above %s hours (from %s)\n" "$LEN_S" "$LIMIT_H" "$LIMIT_SRC"
LONG_REFUSED=0
if [[ "$OVER" == 1 ]]; then
  if [[ "$RULED" != 1 ]]; then
    printf "REFUSED: the pause is longer than %s hours; resume needs the PI's word\n" "$LIMIT_H"
    printf 'PAUSE stays in %s. Once the PI has ruled: RESUME_PI_RULED=1 /bin/bash -p %s %s\n' "$JD" "$0" "$JD"
    echo "   the endpoint check still runs below, for the PI's information"
    LONG_REFUSED=1
  else
    printf '\n!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!\n'
    printf '!!! RESUME_PI_RULED=1: resuming a pause longer than %s hours.\n' "$LIMIT_H"
    printf '!!! This override means the PI has ruled. It is written into PAUSE and recorded with the resume.\n'
    printf '!!! The endpoint check below still runs, and its refusal still stands.\n'
    printf '!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!\n\n'
  fi
fi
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

USE_DRIFT=0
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
  USE_DRIFT=1
fi
if [[ "$LONG_REFUSED" == 1 ]]; then
  printf "REFUSED: the pause is longer than %s hours; resume needs the PI's word (PAUSE stays)\n" "$LIMIT_H"
  exit 1
fi
USE_RULED=0
[[ "$OVER" == 1 && "$RULED" == 1 ]] && USE_RULED=1
if [[ "$USE_DRIFT" == 1 || "$USE_RULED" == 1 ]]; then
  "$PY" -I -c '
import json, os, sys, tempfile, time
flag, report, drift, ruled, length = sys.argv[1], sys.argv[2], sys.argv[3] == "1", sys.argv[4] == "1", float(sys.argv[5])
try:
    fd = os.open(flag, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        d = json.loads(os.read(fd, 4096).decode("utf-8"))
    finally:
        os.close(fd)
except (OSError, ValueError, UnicodeDecodeError):
    d = {}
d = d if isinstance(d, dict) else {}
if drift:
    d.update(resume_accept_drift=True, accepted_at=time.time(), drift=report[-1500:])
if ruled:
    d.update(resume_pi_ruled=True, pi_ruled_at=time.time(), pause_s=length)
fd, tmp = tempfile.mkstemp(prefix=".PAUSE.", dir=os.path.dirname(flag))
try:
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(d, sort_keys=True)[:4000] + "\n")
    os.replace(tmp, flag)
except BaseException:
    os.unlink(tmp)
    raise
' "$FLAG" "$report" "$USE_DRIFT" "$USE_RULED" "$LEN_S" || die "cannot record the override in $FLAG; PAUSE stays"
  echo "the override is in PAUSE; waiting ${SETTLE_S} s so that the runner records it"
  /bin/sleep "$SETTLE_S"
fi
/bin/rm -f -- "$FLAG" || die "cannot remove $FLAG"
printf 'PAUSE removed from %s: the run resumes within about a second\n' "$JD"
