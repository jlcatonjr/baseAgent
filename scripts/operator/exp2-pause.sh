#!/bin/bash -p
# OPERATOR-ONLY: pause a live Experiment 2 paid run (the X15 planning pilot or the confirmatory runner) so that the
# network can be changed with no model call in flight (E2-15; the operator, 27 Nov 2026).
#
# What it does. It creates the file PAUSE in the run's journals folder, then waits, printing the runner's PAUSE.status
# (calls in flight, runs waiting), until the runner reports no call in flight. It then prints
# "quiescent: safe to change networks" and exits 0. Until it does, do not touch the network. The runner
# (ac_sim_exp2.OperatorPause) does the holding: no block opens, no queued run starts, every run waits before its next
# attempt with no reservation, and the calls already out finish and are journaled as usual. A pause only delays calls.
# A full stop during the pause still stops every run. To go on, run exp2-resume.sh on the same folder.
#
# Usage (from your own terminal, never an agent session):
#   /bin/bash -p scripts/operator/exp2-pause.sh <journals folder>
#   <journals folder> is the run's own: <main checkout>/tmp/exp2-planning-pilot/journals/<12 hex> (the pilot) or
#   <main checkout>/tmp/exp2-confirmatory/journals/<12 hex> (the confirmatory runs); any other folder is refused.
#   EXP2_PYTHON: the interpreter that reads PAUSE.status (default: python3 on your PATH), run with -I.
#
# Ctrl-C stops the waiting only: PAUSE stays in place and the run stays paused. If PAUSE exists already, the script
# does not touch it and waits for quiescence. It reads no key and makes no network call. It writes only PAUSE.
[[ $- == *p* ]] || { printf 'STOP: run it as /bin/bash -p <path>\n' >&2; exit 1; }
set -euo pipefail
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
[[ -z "${CLAUDECODE:-}${CLAUDE_CODE_ENTRYPOINT:-}${CODEX_SANDBOX:-}" ]] || die "run this in your own terminal, not an agent session"
[[ -t 0 && -t 1 ]] || die "run this from a terminal (stdin and stdout)"

PY="${EXP2_PYTHON:-$(command -v python3 || true)}"
[[ -n "$PY" ]] || die "no python3 (set EXP2_PYTHON to the absolute path of an interpreter)"
[[ "$PY" == /* ]] || die "EXP2_PYTHON must be an absolute path, not '${PY}'"
[[ -x "$PY" ]] || die "$PY is not executable"
export PATH=/usr/bin:/bin:/usr/sbin:/sbin

[[ $# -eq 1 ]] || die "usage: /bin/bash -p $0 <journals folder>"
ARG="$1"
[[ -n "$ARG" ]] || die "the journals folder is empty"
[[ ! -L "$ARG" ]] || die "$ARG is a symlink, not a run's journals folder"
[[ -d "$ARG" ]] || die "$ARG is not a directory"
JD="$(cd "$ARG" && pwd -P)" || die "cannot resolve $ARG"
[[ "$JD" =~ /tmp/(exp2-planning-pilot|exp2-confirmatory)/journals/[0-9a-f]{12}$ ]] \
  || die "$JD is not a run's journals folder (.../tmp/exp2-planning-pilot/journals/<12 hex> or .../tmp/exp2-confirmatory/journals/<12 hex>)"

FLAG="$JD/PAUSE"
EXISTED=0
if [[ -L "$FLAG" ]]; then die "$FLAG is a symlink; remove it by hand and look into how it got there"; fi
if [[ -e "$FLAG" ]]; then
  [[ -f "$FLAG" ]] || die "$FLAG exists and is not a regular file"
  EXISTED=1
  printf 'PAUSE exists already in %s: waiting for quiescence\n' "$JD"
fi
T0="$("$PY" -I -c 'import time; print(repr(time.time()))')" || die "cannot read the clock"
if [[ "$EXISTED" == 0 ]]; then
  ( set -C; printf 'paused by the operator at %s (exp2-pause.sh, pid %s)\n' "$(/bin/date -u +%Y-%m-%dT%H:%M:%SZ)" "$$" > "$FLAG" ) \
    || die "cannot create $FLAG"
  printf 'PAUSE created in %s\n' "$JD"
fi
echo "waiting for every call in flight to finish (Ctrl-C stops the waiting; the run stays paused)"

exec "$PY" -I -c '
import json, os, sys, time
jd, t0, existed = sys.argv[1], float(sys.argv[2]), sys.argv[3] == "1"
flag, path = os.path.join(jd, "PAUSE"), os.path.join(jd, "PAUSE.status")
FRESH_S = 5.0
last, noted = None, 0.0
try:
    while True:
        if not os.path.lexists(flag):
            print("PAUSE was removed: the run is not paused", flush=True)
            sys.exit(3)
        try:
            with open(path) as f:
                s = json.load(f)
        except (OSError, ValueError):
            s = None
        now = time.time()
        if isinstance(s, dict):
            updated = s.get("updated") if isinstance(s.get("updated"), (int, float)) else 0.0
            since = s.get("paused_since") if isinstance(s.get("paused_since"), (int, float)) else 0.0
            if s.get("runner") == "ended" and (existed or updated >= t0 - 1):
                print("the runner has ended: nothing is in flight", flush=True)
                print("quiescent: safe to change networks", flush=True)
                sys.exit(0)
            if s.get("paused") is True and (existed or since >= t0 - 1) and now - updated <= FRESH_S:
                n, w = s.get("in_flight"), s.get("waiting")
                line = f"paused: {n} call(s) in flight, {w} run(s) waiting"
                if line != last:
                    print(line, flush=True)
                    last = line
                if n == 0:
                    print("quiescent: safe to change networks", flush=True)
                    sys.exit(0)
                time.sleep(0.5)
                continue
        if now - noted >= 10:
            print("no fresh PAUSE.status from the runner yet (it looks about once a second; is the run going?)",
                  flush=True)
            noted = now
        time.sleep(0.5)
except KeyboardInterrupt:
    print("\ninterrupted: PAUSE stays in place; the run stays paused (exp2-resume.sh lifts it)", flush=True)
    sys.exit(130)
' "$JD" "$T0" "$EXISTED"
