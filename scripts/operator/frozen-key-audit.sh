#!/bin/bash -p
# Frozen-key audit (OD10, 2026-11-21): stop if any row signed with a frozen operator key (op-2026, jim-operator-2026-10, op1)
# is not in the freeze baseline, i.e. was signed after the freeze. A preflight for baseAgent's signing scripts.
#
#   /bin/bash -p scripts/operator/frozen-key-audit.sh            audit this repository (the default root)
#   /bin/bash -p scripts/operator/frozen-key-audit.sh <root>...  audit other roots
#
# It runs infrastructureManagement's `scripts/frozen_key_audit.py --check` (IM @security SEC-IM-FROZENKEYAUDIT-2026-11-21,
# PASS; accepted for baseAgent by its own @security review) from a private copy, after checking the script's and the
# baseline's sha256 against the pins below. The audit only reads: it scans CSV and JSON stores for frozen-key signatures,
# recognising renamed copies of the keys by their bytes. It runs under the python.org 3.13 interpreter, by path, with -I
# and an empty environment.
#
# Exit status: 0 clean; 1 forged rows found (stop and tell IM); 2 could not run (stop). Every failure is fail-closed:
# a missing IM checkout, a hash mismatch, a missing interpreter or an audit error exits 2, never 0.
# IMR may point at another checkout of infrastructureManagement; the pins still decide what runs.
[[ $- == *p* ]] || { printf 'STOP: run it as /bin/bash -p <path>\n' >&2; exit 2; }
set -uo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
stop() { printf 'FROZEN-KEY AUDIT: %s - STOP\n' "$1" >&2; exit 2; }

AUDIT_SHA256=b85de5e31c74124f6722fd84f4590db70cd23b8a5a9bd46939d051ff0f6697a6   # rev 6: adds op1 (IM @security PASS; operator shasum, 2026-11-21)
BASELINE_SHA256=7406903c1172d90864f009f5b8dc4761e82115a8cbc2bb5d9c0b70e983f6cf56   # frozen-key-baseline-2026-11-21b.json (231 signatures)
PY=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13   # by path; never from the environment
IMR="${IMR:-$HOME/githubrepositories/infrastructureManagement}"
REPO="$(cd "$(/usr/bin/dirname "$0")/../.." && pwd -P)" || stop "cannot resolve the repository root"
[[ $# -gt 0 ]] || set -- "$REPO"

[[ -x "$PY" ]] || stop "interpreter $PY not found (the audit needs python.org 3.13 by path)"
SRC="$IMR/scripts/frozen_key_audit.py"; BASE="$IMR/references/frozen-key-baseline-2026-11-21b.json"
[[ -f "$SRC" && ! -L "$SRC" ]] || stop "$SRC is missing or a link"
[[ -f "$BASE" && ! -L "$BASE" ]] || stop "$BASE is missing or a link"
W="$(/usr/bin/mktemp -d)" || stop "cannot make a temporary directory"
trap '/bin/rm -rf -- "$W"' EXIT
/bin/cp -- "$SRC" "$W/a.py" && /bin/cp -- "$BASE" "$W/b.json" || stop "copy failed"
[[ "$(/usr/bin/shasum -a 256 "$W/a.py" | /usr/bin/cut -d' ' -f1)" == "$AUDIT_SHA256" ]] || stop "audit script hash mismatch"
[[ "$(/usr/bin/shasum -a 256 "$W/b.json" | /usr/bin/cut -d' ' -f1)" == "$BASELINE_SHA256" ]] || stop "baseline hash mismatch"

out="$(/usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin "$PY" -I "$W/a.py" --check "$W/b.json" "$@" 2>&1)"; rc=$?
printf '%s\n' "$out"
if [[ $rc -eq 0 ]]; then
  # rev 6 counts a directory removed mid-scan instead of failing; IM's rule is to re-run, so that is not a clean result.
  vanished="$(printf '%s\n' "$out" | /usr/bin/sed -n 's/^frozen-key audit: clean (.* \([0-9][0-9]*\) dirs removed mid-scan.*/\1/p' | /usr/bin/tail -1)"
  [[ "$vanished" =~ ^[0-9]+$ ]] || stop "no mid-scan count in the audit's output (unexpected revision?)"
  [[ "$vanished" -eq 0 ]] || stop "$vanished directories were removed mid-scan; re-run the audit"
  echo "FROZEN-KEY AUDIT: CLEAN"; exit 0
elif [[ $rc -eq 1 ]] && printf '%s\n' "$out" | /usr/bin/grep -q '^FORGED?'; then
  echo "FROZEN-KEY AUDIT: FORGED ROWS FOUND - STOP (tell IM)" >&2; exit 1
fi
stop "could not run (exit $rc)"
