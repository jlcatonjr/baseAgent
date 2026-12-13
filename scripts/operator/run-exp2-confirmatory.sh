#!/bin/bash -p
# OPERATOR-ONLY: EP10 confirmatory launcher for Experiment 2 (registration §12 item 3, §13 item 1).
#
# Enforces the registered pre-launch environment requirements before invoking the confirmatory runner
# (`Projects/AgenticCapital/experiment2/sim/exp2_confirmatory.py`):
#   1. operator terminal (stdin and stdout) and non-agent-session guard;
#   2. mains power (macOS: `pmset -g batt` must report `'AC Power'`; Linux: an online `Mains` supply under
#      `/sys/class/power_supply/`); fails closed if on battery or undetermined;
#   3. held sleep assertion for the entire live run (macOS: `/usr/bin/caffeinate -i -s`; Linux:
#      `/usr/bin/systemd-inhibit --what=sleep:idle --mode=block`); fails closed if unavailable;
#   4. one-runner guard: refuses if another Experiment 2 runner process is active;
#   5. dry-run gate: runs `exp2_confirmatory.py` without `--live`, checks exit 0, extracts `plan_sha256`,
#      and refuses if the dry run reports `not ready:`;
#   6. `CHECK_ONLY=1` stops after all checks with zero spend;
#   7. server mode (`EXP2_HOST=server`; the PI's approval of 12 Dec 2026, recorded in DEVIATIONS.md Deviation 6):
#      on a DigitalOcean VM, which has no battery and does not sleep, checks 2 and 3 are replaced by a check that
#      the machine is a DigitalOcean droplet (`/sys/class/dmi/id/sys_vendor` = `DigitalOcean`), and the launcher
#      requires `EXP2_EXPECT_PLAN` (64 hex) and refuses unless the dry run prints exactly that plan_sha256. Every
#      other gate is unchanged. Unset keeps the laptop checks; any other value stops. The plan-match and DigitalOcean
#      success paths are tested only on a DigitalOcean VM (no test override of the vendor file, by design);
#   8. confirmation (`ASSUME_YES=1` supported per operator decision 2026-10-19, logged to
#      `tmp/operator/assume-yes.log`, `/dev/tty` required) before `exec`ing the live run under the sleep assertion.
#
# Usage (from your own terminal, never an agent session):
#   [CHECK_ONLY=1] [ASSUME_YES=1] [EXP2_PYTHON=/abs/path/to/python] \
#     /bin/bash -p scripts/operator/run-exp2-confirmatory.sh --blocks 1-175
#   on the droplet: EXP2_HOST=server EXP2_EXPECT_PLAN=<64 hex> [CHECK_ONLY=1] ... --blocks 54-212
#
# `--live` is refused in arguments: this script adds `--live` last, only after every check and confirmation.
# The runner itself enforces the cryptographic/wheel identity gate (`identity.require_confirmatory_exp2`) and
# `plan/EXP2-APPROVED.json` before reading `.env`.
[[ $- == *p* ]] || { printf 'STOP: run it as /bin/bash -p <path>\n' >&2; exit 1; }
set -euo pipefail
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
[[ -z "${CLAUDECODE:-}${CLAUDE_CODE_ENTRYPOINT:-}${CODEX_SANDBOX:-}${CODEX_THREAD_ID:-}${COPILOT_CLI:-}${GOOSE_SESSION:-}" ]] || die "run this in your own terminal, not an agent session"
[[ -t 0 && -t 1 ]] || die "run this from a terminal (stdin and stdout)"

PY="${EXP2_PYTHON:-$(command -v python3 || true)}"
[[ -n "$PY" ]] || die "no python3 (set EXP2_PYTHON to the absolute path of the interpreter)"
[[ "$PY" == /* ]] || die "EXP2_PYTHON must be an absolute path, not '${PY}'"
[[ -x "$PY" ]] || die "$PY is not executable"
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export GIT_TERMINAL_PROMPT=0

ASSUME_YES="${ASSUME_YES:-}"; CHECK_ONLY="${CHECK_ONLY:-}"
EXP2_HOST="${EXP2_HOST:-}"; EXP2_EXPECT_PLAN="${EXP2_EXPECT_PLAN:-}"
[[ "$EXP2_HOST" == "" || "$EXP2_HOST" == server ]] || die "EXP2_HOST must be 'server' or unset"
if [[ "$EXP2_HOST" == server ]]; then
  [[ "$EXP2_EXPECT_PLAN" =~ ^[0-9a-f]{64}$ ]] || die "EXP2_HOST=server requires EXP2_EXPECT_PLAN (the approved 64-hex plan_sha256)"
else
  [[ -z "$EXP2_EXPECT_PLAN" ]] || die "EXP2_EXPECT_PLAN is used only with EXP2_HOST=server"
fi
[[ "$ASSUME_YES" == "" || "$ASSUME_YES" == 1 ]] || die "ASSUME_YES must be 1 or unset"
[[ "$CHECK_ONLY" == "" || "$CHECK_ONLY" == 1 ]] || die "CHECK_ONLY must be 1 or unset"

# Strict argument allowlist: accept ONLY `--blocks <spec>` or `--blocks=<spec>`.
# Rejects `--live`, any abbreviated option (`--l`, `--li`, `--liv`, etc.), and any unknown flag.
BLOCKS_VAL=""
if [[ $# -eq 2 && "$1" == "--blocks" ]]; then
  BLOCKS_VAL="$2"
elif [[ $# -eq 1 && "$1" == --blocks=* ]]; then
  BLOCKS_VAL="${1#--blocks=}"
else
  die "only '--blocks <range-or-list>' is accepted (do not pass --live or extra arguments)"
fi
[[ "$BLOCKS_VAL" =~ ^[0-9]+([,-][0-9]+)*$ ]] || die "invalid --blocks value '${BLOCKS_VAL}' (expected e.g. 1-175 or 1,2,5)"

REPO="$(cd "$(/usr/bin/dirname "$0")/../.." && pwd -P)" || die "cannot resolve the repository root"
g() { /usr/bin/env GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null /usr/bin/git -c core.hooksPath=/dev/null "$@"; }
COMMON="$(g -C "$REPO" rev-parse --path-format=absolute --git-common-dir)" || die "$REPO is not a git checkout"
MAIN="$(/usr/bin/dirname "$COMMON")"
AY_LOG="$MAIN/tmp/operator/assume-yes.log"
ay_log() {
  /bin/mkdir -p "$(/usr/bin/dirname "$AY_LOG")"
  printf '%s\t%s\t%s\n' "$(/bin/date -u +%Y-%m-%dT%H:%M:%SZ)" "$(/usr/bin/basename "$0")" "$1" >> "$AY_LOG"
}
check_only_stop() {
  [[ "$CHECK_ONLY" != 1 ]] || { printf 'CHECK_ONLY: every check passed; stopping before: %s\n' "$1"; exit 0; }
}
ask() {
  local a
  if [[ "$ASSUME_YES" == 1 ]]; then
    printf '%s [y/N] y (ASSUME_YES)\n' "$1"
    ay_log "$1"
    return 0
  fi
  read -r -p "$1 [y/N] " a || return 1
  [[ "$a" == [yY] ]]
}
if [[ "$ASSUME_YES" == 1 && "$CHECK_ONLY" != 1 ]]; then
  { : < /dev/tty; } 2>/dev/null || die "ASSUME_YES still needs a controlling terminal (/dev/tty)"
  printf 'ASSUME_YES=1: the live-run prompt is answered y and logged to %s\n' "$AY_LOG"
fi

RUNNER="$REPO/Projects/AgenticCapital/experiment2/sim/exp2_confirmatory.py"
[[ -f "$RUNNER" ]] || die "confirmatory runner not found at $RUNNER"

# ---- 1. mains power and sleep-assertion capability (§12 item 3, §13 item 1) ----------------------------------------
OS="$(/usr/bin/uname -s)"
SLEEP_CMD=()
if [[ "$EXP2_HOST" == server ]]; then
  OS="server-$OS"
fi
case "$OS" in
  server-Linux)
    VENDOR_FILE=/sys/class/dmi/id/sys_vendor
    [[ -r "$VENDOR_FILE" ]] || die "server mode: cannot read $VENDOR_FILE; cannot verify a DigitalOcean VM"
    VENDOR="$(/bin/cat "$VENDOR_FILE")"
    [[ "$VENDOR" == "DigitalOcean" ]] || die "server mode: not a DigitalOcean VM (sys_vendor: '$VENDOR')"
    printf 'power: server mode, DigitalOcean VM verified (sys_vendor %s); no battery or sleep on this host\n' "$VENDOR"
    ;;
  server-*)
    die "server mode runs only on Linux (got '${OS#server-}')"
    ;;
  Darwin)
    [[ -x /usr/bin/pmset ]] || die "/usr/bin/pmset not found; cannot verify mains power"
    BATT_OUT="$(/usr/bin/pmset -g batt 2>&1)" || die "pmset -g batt failed: $BATT_OUT"
    FIRST_LINE="$(printf '%s\n' "$BATT_OUT" | /usr/bin/head -n 1)"
    [[ "$FIRST_LINE" == *"'AC Power'"* ]] || die "mains power required (pmset reports: $FIRST_LINE)"
    [[ -x /usr/bin/caffeinate ]] || die "/usr/bin/caffeinate not found; cannot hold sleep assertion"
    SLEEP_CMD=(/usr/bin/caffeinate -i -s --)
    printf 'power: AC Power verified (%s)\n' "$FIRST_LINE"
    printf 'sleep: will hold assertion via /usr/bin/caffeinate -i -s\n'
    ;;
  Linux)
    MAINS_OK=0
    for ps_dir in /sys/class/power_supply/*; do
      [[ -f "$ps_dir/type" && -f "$ps_dir/online" ]] || continue
      if [[ "$(/bin/cat "$ps_dir/type")" == "Mains" && "$(/bin/cat "$ps_dir/online")" == "1" ]]; then
        MAINS_OK=1
        break
      fi
    done
    [[ "$MAINS_OK" == 1 ]] || die "mains power required (no online Mains supply in /sys/class/power_supply)"
    [[ -x /usr/bin/systemd-inhibit ]] || die "/usr/bin/systemd-inhibit not found; cannot hold sleep assertion"
    SLEEP_CMD=(/usr/bin/systemd-inhibit --what=sleep:idle --who=baseAgent-exp2 --why="Experiment 2 confirmatory run" --mode=block --)
    printf 'power: online Mains supply verified\n'
    printf 'sleep: will hold assertion via /usr/bin/systemd-inhibit\n'
    ;;
  *)
    die "unsupported OS '$OS' for mains-power and sleep-assertion checks"
    ;;
esac

# ---- 2. one-runner guard (machine-local flock + process-list defense-in-depth) -----------------------------------------------
LOCK_FILE="${EXP2_LOCK_FILE:-$MAIN/tmp/operator/exp2-runner.lock}"
/bin/mkdir -p "$(/usr/bin/dirname "$LOCK_FILE")"
"$PY" -c '
import fcntl, os, sys
p = sys.argv[1]
fd = os.open(p, os.O_CREAT | os.O_RDWR, 0o600)
try:
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    sys.exit(1)
finally:
    os.close(fd)
' "$LOCK_FILE" || die "another Experiment 2 runner holds lock $LOCK_FILE"

# Process list: macOS uses its own (BSD) /bin/ps; Linux reads /proc directly, so the runner image needs no procps
# (Debian bookworm's procps carries CVE-2023-4016, unfixed there; operator decision 2026-12-12).
list_processes() {
  if [[ "$(/usr/bin/uname -s)" == Darwin ]]; then
    /bin/ps -axo pid=,command=
  else
    [[ -r /proc/1/cmdline ]] || return 1
    # /proc mounted with hidepid or subset=pid would silently hide other users' runners: refuse (@security, 2026-12-12)
    /usr/bin/grep -qE '^[^ ]+ [^ ]+ [^ ]+ [^ ]+ /proc .*(hidepid=([1-9]|invisible|noaccess)|subset=pid)' /proc/self/mountinfo \
      && return 1
    local d cmd
    for d in /proc/[0-9]*; do
      cmd="$(/usr/bin/tr '\0' ' ' < "$d/cmdline" 2>/dev/null)" || continue
      [[ -n "$cmd" ]] && printf '%s %s\n' "${d#/proc/}" "$cmd"
    done
    return 0
  fi
}
PS_OUT="$(list_processes)" || die "could not list processes; cannot check for another Experiment 2 runner"
[[ -n "$PS_OUT" ]] || die "the process list was empty; cannot check for another Experiment 2 runner"
BUSY="$(printf '%s\n' "$PS_OUT" | /usr/bin/grep -E '(^|[ /])(experiments/exp2/(comprehension_pilot|card_screen|throughput_probe)\.py|exp2_(pilot|confirmatory)\.py|ac_sim_exp2\.py)([ ]|$)' | /usr/bin/grep -v grep || true)"
[[ -z "$BUSY" ]] || die "another Experiment 2 runner is active: $BUSY"
printf 'guard: no other Experiment 2 runner active (lock %s available)\n' "$LOCK_FILE"

# ---- 3. dry-run gate -----------------------------------------------------------------------------------------------
printf '== dry run (no key read, no spend)\n'
DRY_OUT="$("$PY" "$RUNNER" --blocks "$BLOCKS_VAL" 2>&1)" || { printf '%s\n' "$DRY_OUT" >&2; die "dry run failed"; }
printf '%s\n' "$DRY_OUT"
if printf '%s\n' "$DRY_OUT" | /usr/bin/grep -q '^not ready:'; then
  die "dry run reported plan not ready"
fi
PLAN_LINES="$(printf '%s\n' "$DRY_OUT" | /usr/bin/grep -E '^plan_sha256 [0-9a-f]{64}$' | /usr/bin/cut -d' ' -f2 || true)"   # grep -E, not awk: mawk lacks {n}
[[ "$(printf '%s\n' "$PLAN_LINES" | /usr/bin/grep -c .)" == 1 ]] \
  || die "dry run did not print exactly one valid 64-hex plan_sha256"
PLAN_SHA="$PLAN_LINES"
if [[ "$EXP2_HOST" == server && "$PLAN_SHA" != "$EXP2_EXPECT_PLAN" ]]; then
  die "server mode: the dry run's plan_sha256 $PLAN_SHA is not the approved $EXP2_EXPECT_PLAN"
fi
printf 'dry run: OK (plan_sha256 %s)\n' "$PLAN_SHA"

check_only_stop "start live Experiment 2 confirmatory run (plan ${PLAN_SHA:0:12})"

# ---- 4. confirmation and live launch under held sleep assertion + flock --------------------------------------------
HOLD="under held sleep assertion"; [[ "$EXP2_HOST" == server ]] && HOLD="on the DigitalOcean VM (no sleep assertion needed)"
ask "Start LIVE Experiment 2 confirmatory run (plan ${PLAN_SHA:0:12}) ${HOLD}?" \
  || die "operator declined"

printf '== launching LIVE confirmatory run %s, lock %s\n' "$HOLD" "$LOCK_FILE"
exec "$PY" -c '
import fcntl, os, subprocess, sys
lock_path = sys.argv[1]
cmd = sys.argv[2:]
fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
try:
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    sys.stderr.write(f"STOP: another Experiment 2 runner holds lock {lock_path}\n")
    sys.exit(1)
os.ftruncate(fd, 0)
os.write(fd, f"pid={os.getpid()}\n".encode())
res = subprocess.run(cmd)
sys.exit(res.returncode)
' "$LOCK_FILE" ${SLEEP_CMD[@]+"${SLEEP_CMD[@]}"} "$PY" "$RUNNER" --blocks "$BLOCKS_VAL" --live
