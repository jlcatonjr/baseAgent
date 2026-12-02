#!/bin/bash -p
# Experiment 1, T51: write the within-period turn paths of one model's published runs, from its run journals.
# For Kevin's machine, where the journals are. Reads the journals read-only, makes no model call, reads no key, and
# writes only gains by turn, each period's trades (turn, buyer id, seller id) and its stop cause
# (baseagent-turn-paths/v2). Every check fails closed. Nothing is pushed, committed or deleted.
#
#   CHECKOUT=<the model's run checkout> MODEL_DIR=<folder with its *.result.json and journals> \
#   CONFIG=experiment1_vNN.json PY=<that model's .venv-exp1/bin/python> \
#   /bin/bash -p <this file>
#
# CONFIG and the run checkout are the ones results/t51/README.md ("The analyses") names for the model. Output:
# $HOME/exp1-turn-paths/t51/<model folder name>.turn_paths.json, written once. Add CHECK_ONLY=1 to run the checks only.
[[ $- == *p* ]] || { printf 'STOP: run this as /bin/bash -p <path>\n' >&2; exit 1; }
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
: "${CHECKOUT:?set CHECKOUT}" "${MODEL_DIR:?set MODEL_DIR}" "${CONFIG:?set CONFIG}" "${PY:?set PY}"
CHECK_ONLY="${CHECK_ONLY:-}"
OUT="$HOME/exp1-turn-paths/t51"
outside_git() { [[ -d "$1" ]] || return 1; local e; e=$(git -C "$1" rev-parse --show-toplevel 2>&1 >/dev/null || true)
  [[ "$e" == *"not a git repository"* ]]; }
[[ -z "${CLAUDECODE:-}${CLAUDE_CODE_ENTRYPOINT:-}" ]] || die "run this in your own terminal, not an agent session"
( cd "$HERE" && shasum -a 256 -c SHA256SUMS >/dev/null ) || die "this bundle's files differ from its SHA256SUMS"
[[ "$CONFIG" =~ ^experiment1_v[0-9]+\.json$ ]] || die "CONFIG must be experiment1_vNN.json"
E="$CHECKOUT/Projects/AgenticCapital/experiment1"
[[ -f "$E/sim/ac_sim02.py" && -f "$E/config/$CONFIG" ]] || die "$CHECKOUT is not a baseAgent checkout with $CONFIG"
[[ -z "$(git -C "$CHECKOUT" status --porcelain -- Projects/AgenticCapital/experiment1/sim Projects/AgenticCapital/experiment1/config)" ]] \
  || die "the checkout's experiment1 sim/ or config/ has local changes"
[[ -d "$MODEL_DIR" && ! -L "$MODEL_DIR" ]] || die "MODEL_DIR is not a folder"
ls "$MODEL_DIR"/*.result.json >/dev/null 2>&1 || die "MODEL_DIR has no *.result.json"
[[ -x "$PY" ]] || die "PY is not executable"
"$PY" -I -c 'import sys; sys.exit(sys.version_info[:2] < (3, 11))' || die "PY must be Python 3.11 or later"
"$PY" -I -c 'from baseagent.production import journal' || die "PY has no baseagent.production (use the model's .venv-exp1)"
mkdir -p "$OUT"; outside_git "$OUT" || die "$OUT must lie outside every git working tree"
DEST="$OUT/$(basename "$MODEL_DIR").turn_paths.json"
[[ ! -e "$DEST" ]] || die "$DEST exists; move it away first (it is never replaced)"
head=$(env -u OPENROUTER_API_KEY EXP1_CONFIG="$CONFIG" EXP1_FRAMEWORK=installed "$PY" -I -c "
import sys; sys.path.insert(0, '$E/sim'); import ac_sim02 as S; print(S.FRAMEWORK_SOURCE, S.CODE_ID.get('harness_head'))")
printf 'driver identity: %s\n' "$head"
[[ "$head" =~ ^installed\ [0-9a-f]{40}$ ]] || die "the driver's code identity does not verify ($head): check CHECKOUT, CONFIG and PY"
SPEED_SHA=$(grep ' speed.py$' "$HERE/SHA256SUMS" | cut -d' ' -f1)
printf 'checks passed; output %s\n' "$DEST"
[[ "$CHECK_ONLY" != 1 ]] || { printf 'CHECK_ONLY: stopping before reading the journals\n'; exit 0; }
env -u OPENROUTER_API_KEY EXP1_CONFIG="$CONFIG" EXP1_FRAMEWORK=installed EXP1_SPEED_PY="$HERE/speed.py" EXP1_SPEED_SHA="$SPEED_SHA" \
  "$PY" -I "$HERE/exp1_turn_paths.py" t51 "$E" "$MODEL_DIR" "$DEST"
printf '\nSHA-256: '; shasum -a 256 "$DEST"
printf 'Send the file and its SHA-256 for the release; it is LLM-arm outcome data, so keep it out of every repository until a release covers it.\n'
