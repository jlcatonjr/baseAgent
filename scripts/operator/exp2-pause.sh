#!/bin/bash -p
# OPERATOR-ONLY: pause a live Experiment 2 paid run (the X15 planning pilot or the confirmatory runner) so that the
# network can be changed with no model call in flight (E2-15; the operator, 27 Nov 2026).
#
# When. Pause only for an operator-side network or infrastructure change: never in response to replies, outcomes,
# breaches, retry rates or provider errors (@abm-methodology-expert, F5; the PI, D5-05, 28 Nov 2026). Every pause
# names its reason. A pause longer than 2 hours flags its runs for the drift analysis, and one longer than 24 hours
# needs the PI's word to resume (D5-06; exp2-resume.sh enforces it).
#
# What it does. It creates the file PAUSE in the run's journals folder, holding {"reason", "t", "pid"} as JSON, then
# waits, printing the runner's PAUSE.status (calls in flight, runs waiting), until the runner reports no call in
# flight. It then prints "quiescent: safe to change networks" and exits 0. Until it does, do not touch the network. The
# runner (ac_sim_exp2.OperatorPause) does the holding: no block opens, no queued run starts, every run waits before its
# next attempt with no reservation, and the calls already out finish and are journaled as usual. A pause only delays
# calls. A full stop during the pause still stops every run. The runner records every pause, resume and stop during a
# pause in <journals folder>/pauses.jsonl. To go on, run exp2-resume.sh on the same folder.
#
# Usage (from your own terminal, never an agent session):
#   /bin/bash -p scripts/operator/exp2-pause.sh <journals folder> <reason>
#   <journals folder> is the run's own, under this repository's main checkout (found through git's common directory):
#     <main checkout>/tmp/exp2-planning-pilot/journals/<12 hex>   (the pilot)
#     <main checkout>/tmp/exp2-confirmatory/journals/<12 hex>     (the confirmatory runs)
#   It is resolved with `pwd -P` first; a symlinked folder, and any other folder, is refused.
#   <reason> is one of: network-change, infrastructure (the PI, D5-05: there is no other reason).
#   EXP2_PYTHON: the interpreter that reads PAUSE.status (default: python3 on your PATH), run with -I.
#   EXP2_PAUSE_WAIT_S: how often it reads PAUSE.status (default 0.5 s); leave it unset (the tests set it lower).
#
# Ctrl-C stops the waiting only: PAUSE stays in place and the run stays paused. If PAUSE exists already, the script
# does not touch it and waits for quiescence. A status counts only if the runner wrote it after PAUSE was made (its
# `updated` is later than PAUSE's mtime), so a status an earlier run left behind is ignored (@security F1). It reads no
# key and makes no network call. It writes only PAUSE, whole, through a temporary file in the same folder.
[[ $- == *p* ]] || { printf 'STOP: run it as /bin/bash -p <path>\n' >&2; exit 1; }
set -euo pipefail
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
[[ -z "${CLAUDECODE:-}${CLAUDE_CODE_ENTRYPOINT:-}${CODEX_SANDBOX:-}" ]] || die "run this in your own terminal, not an agent session"
[[ -t 0 && -t 1 ]] || die "run this from a terminal (stdin and stdout)"

PY="${EXP2_PYTHON:-$(command -v python3 || true)}"
[[ -n "$PY" ]] || die "no python3 (set EXP2_PYTHON to the absolute path of an interpreter)"
[[ "$PY" == /* ]] || die "EXP2_PYTHON must be an absolute path, not '${PY}'"
[[ -x "$PY" ]] || die "$PY is not executable"
WAIT_S="${EXP2_PAUSE_WAIT_S:-0.5}"   # how often it reads PAUSE.status, in seconds (default 0.5; the tests set it lower)
[[ "$WAIT_S" =~ ^[0-9]+([.][0-9]+)?$ ]] || die "EXP2_PAUSE_WAIT_S must be a number of seconds, not '${WAIT_S}'"
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export GIT_TERMINAL_PROMPT=0

USAGE="usage: /bin/bash -p $0 <journals folder> <network-change|infrastructure>
  pause only for an operator-side network or infrastructure change; never in response to replies, outcomes,
  breaches, retry rates or provider errors"
[[ $# -eq 2 ]] || die "$USAGE"
ARG="$1"; REASON="$2"
case "$REASON" in
  network-change|infrastructure) ;;
  *) die "the reason must be network-change or infrastructure, not '${REASON}'
$USAGE" ;;
esac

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
EXISTED=0
if [[ -L "$FLAG" ]]; then die "$FLAG is a symlink; remove it by hand and look into how it got there"; fi
if [[ -e "$FLAG" ]]; then
  [[ -f "$FLAG" ]] || die "$FLAG exists and is not a regular file"
  EXISTED=1
  printf 'PAUSE exists already in %s: it is kept as it is (reason %s not written); waiting for quiescence\n' "$JD" "$REASON"
fi
T0="$("$PY" -I -c 'import time; print(repr(time.time()))')" || die "cannot read the clock"
if [[ "$EXISTED" == 0 ]]; then
  # Written whole to a temporary file in the folder, then linked to PAUSE in one step (the link fails if PAUSE exists),
  # so the runner never reads an empty or partial PAUSE (#544 CI).
  "$PY" -I -c '
import json, os, sys, tempfile, time
flag, reason, pid = sys.argv[1], sys.argv[2], int(sys.argv[3])
note = json.dumps({"reason": reason, "t": time.time(), "pid": pid}, sort_keys=True) + "\n"
fd, tmp = tempfile.mkstemp(prefix=".PAUSE.new.", dir=os.path.dirname(flag))
try:
    with os.fdopen(fd, "w") as f:
        f.write(note)
        f.flush()
        os.fsync(f.fileno())
    os.link(tmp, flag)
finally:
    os.unlink(tmp)
' "$FLAG" "$REASON" "$$" || die "cannot create $FLAG"
  printf 'PAUSE created in %s (reason %s)\n' "$JD" "$REASON"
fi
echo "waiting for every call in flight to finish (Ctrl-C stops the waiting; the run stays paused)"

exec "$PY" -I -c '
import json, os, sys, time
jd, t0, existed, wait = sys.argv[1], float(sys.argv[2]), sys.argv[3] == "1", float(sys.argv[4])
if not 0 < wait <= 60:
    sys.exit("EXP2_PAUSE_WAIT_S must be above 0 and at most 60 seconds")
flag, path = os.path.join(jd, "PAUSE"), os.path.join(jd, "PAUSE.status")
FRESH_S = 5.0
last, noted = None, 0.0


def num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0
try:
    while True:
        try:
            ref = os.lstat(flag).st_mtime          # a status counts only if written after PAUSE was made
        except FileNotFoundError:
            print("PAUSE was removed: the run is not paused", flush=True)
            sys.exit(3)
        if not existed:
            ref = min(ref, t0 - 1)
        try:
            with open(path) as f:
                s = json.load(f)
        except (OSError, ValueError):
            s = None
        now = time.time()
        if isinstance(s, dict):
            updated, since = num(s.get("updated")), num(s.get("paused_since"))
            if s.get("runner") == "ended" and updated > ref:
                print("the runner has ended: nothing is in flight", flush=True)
                print("quiescent: safe to change networks", flush=True)
                sys.exit(0)
            if s.get("paused") is True and updated > ref and since >= ref - 1 and now - updated <= FRESH_S:
                n, w, why = s.get("in_flight"), s.get("waiting"), s.get("reason")
                line = f"paused ({why}): {n} call(s) in flight, {w} run(s) waiting"
                if line != last:
                    print(line, flush=True)
                    last = line
                if n == 0:
                    print("quiescent: safe to change networks", flush=True)
                    sys.exit(0)
                time.sleep(wait)
                continue
        if now - noted >= 10:
            print("no fresh PAUSE.status from the runner yet (it looks about once a second; is the run going?)",
                  flush=True)
            noted = now
        time.sleep(wait)
except KeyboardInterrupt:
    print("\ninterrupted: PAUSE stays in place; the run stays paused (exp2-resume.sh lifts it)", flush=True)
    sys.exit(130)
' "$JD" "$T0" "$EXISTED" "$WAIT_S"
