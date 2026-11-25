#!/bin/bash -p
# OPERATOR-ONLY: sign one release record (baseagent-release/v1, metaplan C4) with the pinned operator key.
#
#   CHECK_ONLY=1 /bin/bash -p scripts/operator/sign-release.sh references/releases/<id>.json   every check, no signing
#   ASSUME_YES=1 /bin/bash -p scripts/operator/sign-release.sh references/releases/<id>.json   the command is the "yes"
#                /bin/bash -p scripts/operator/sign-release.sh references/releases/<id>.json   asks before signing
#
# Run it in your own Terminal, never in an agent session (it refuses). It:
#   1. checks the record: a regular file at references/releases/<id>.json, not TEMPLATE or test*, unsigned, no
#      template keys; prints its terms (paths and hashes only, never a released file's contents) and its payload
#      sha256, which step 3 passes to the helper: a record changed after this summary is refused, not signed;
#   2. checks the pinned public key file's sha256 and the helper's sha256 (it runs a private copy of the helper with
#      `python -I`, so no repository code runs in the process that holds the key);
#   3. reads the Ed25519 private key for this one command from the agent-denied key folder
#      (~/.config/agentteams/keys/decision-signing-opr-2026-11.pem, OD15 -- one custody location, no Keychain copy)
#      and feeds it to the helper on stdin: never in argv or the environment, never printed. The helper refuses a
#      key that is not the pinned key's private half;
#   4. verifies the signed record with `python -m baseagent.analytics.releases check <id>` in a process without the key.
# It does not commit or push: review the record and commit it yourself.
#
# Key file (OD15): the private key lives only at ~/.config/agentteams/keys/decision-signing-opr-2026-11.pem -- a
# regular file you own, mode 600, in a mode-700 directory (the agent-denied folder every signer uses). Do NOT create
# a macOS Keychain item for it.
# Conventions (.claude/CLAUDE.md, operator decision 2026-10-19): ASSUME_YES=1 answers the one y/N (signing; not
# destructive) and logs it to tmp/operator/assume-yes.log; set it per command, never export it. Every check still runs
# and fails closed. An auto-answered prompt never replaces a @security clearance, a waiver or a HALT.
[[ $- == *p* ]] || { printf 'STOP: run it as /bin/bash -p <path>\n' >&2; exit 1; }
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
die() { printf 'STOP: %s\n' "$*" >&2; exit 1; }
[[ -z "${CLAUDECODE:-}${CLAUDE_CODE_ENTRYPOINT:-}${CODEX_SANDBOX:-}" ]] || die "run this in your own terminal, not an agent session"
[[ "$(/usr/bin/uname -s)" == Darwin ]] || die "this script reads the key from the macOS Keychain; run it on the operator's Mac"

ASSUME_YES="${ASSUME_YES:-}"; CHECK_ONLY="${CHECK_ONLY:-}"
REPO="$(cd "$(/usr/bin/dirname "$0")/../.." && pwd -P)"
AY_LOG="$REPO/tmp/operator/assume-yes.log"   # gitignored
ay_log() { /bin/mkdir -p "$(/usr/bin/dirname "$AY_LOG")"; printf '%s\t%s\t%s\n' "$(/bin/date -u +%Y-%m-%dT%H:%M:%SZ)" "$(/usr/bin/basename "$0")" "$1" >> "$AY_LOG"; }
ask() {
  local a
  if [[ "$ASSUME_YES" == 1 ]]; then printf '%s [y/N] y (ASSUME_YES)\n' "$1"; ay_log "$1"; return 0; fi
  read -r -p "$1 [y/N] " a; [[ "$a" == [yY] ]]
}
check_only_stop() { [[ "$CHECK_ONLY" != 1 ]] || { printf 'CHECK_ONLY: every check passed; stopping before: %s\n' "$1"; exit 0; }; }
if [[ "$ASSUME_YES" == 1 ]]; then
  [[ -t 1 ]] || die "ASSUME_YES still needs a terminal on stdout"
  { : < /dev/tty; } 2>/dev/null || die "ASSUME_YES still needs a controlling terminal (/dev/tty)"
  printf 'ASSUME_YES=1: the signing prompt is answered y and logged to %s\n' "$AY_LOG"
elif [[ "$CHECK_ONLY" != 1 ]]; then
  [[ -t 0 ]] || die "run this interactively (or set ASSUME_YES=1 for this command)"
fi

# ---- pins --------------------------------------------------------------------------------------------------------
KEY_ID=opr-2026-11
KEY_FILE="$HOME/.config/agentteams/keys/decision-signing-opr-2026-11.pem"   # OD15: the one custody copy; never a Keychain item
PUB="$REPO/.github/agents/references/authorized-verify-keys/$KEY_ID.pub.pem"
PUB_SHA256=d22faa83b674abe6b1e3207a4f13fc17c5ddd367e35e0c60c69163eddbd9dab7   # = PINNED_KEYS[opr-2026-11] in releases.py
HELPER="$REPO/scripts/operator/sign_release.py"
HELPER_SHA256=c3574270ac1a71cfa0f593ee04598f2476d3e8e2ede4d1c32ffada0f63538b31
# The signing python is IM's root-owned python.org-based signer (SEC-IM-SIGNERPYORG-2026-11-21): it has
# `cryptography` (macOS LibreSSL can't read Ed25519 keys). NOT the anaconda/Homebrew venvs, whose base interpreter
# and stdlib are user-writable (SEC-IM-SIGNERBASE-2026-11-21, OD10). The preflight below checks it is root-owned.
SIGNER_VENV=/opt/agentteams-signer/venv-v1.2.1-pyorg
PY="$SIGNER_VENV/bin/python"
PY_BASE=/Library/Frameworks/Python.framework/Versions/3.13
# OD10 and its amendments (the operator, 2026-11-21): op-2026, jim-operator-2026-10 and op1 are frozen and rotated onto opr-2026-11. A frozen
# key never signs again; this script signs only after KEY_ID, PUB and PUB_SHA256 move to the new key.
FROZEN_KEYS=" op-2026 jim-operator-2026-10 op1 "
[[ "$FROZEN_KEYS" != *" $KEY_ID "* ]] || die "$KEY_ID is frozen (OD10, 2026-11-21); move this script to opr-2026-11 first"

# ---- 1. the record -----------------------------------------------------------------------------------------------
[[ $# -eq 1 ]] || die "usage: /bin/bash -p $0 references/releases/<id>.json"
ARG="$1"
[[ "$ARG" != /* ]] || ARG="${ARG#"$REPO"/}"
[[ "$ARG" =~ ^references/releases/([A-Za-z0-9][A-Za-z0-9_.-]{0,127})\.json$ ]] || die "the record must be references/releases/<id>.json"
ID="${BASH_REMATCH[1]}"
[[ "$ID" != *..* ]] || die "the id contains '..'"
case "$ID" in TEMPLATE|[Tt][Ee][Ss][Tt]*) die "$ID is a template or test id; it is never signed" ;; esac
FILE="$REPO/$ARG"
[[ -f "$FILE" && ! -L "$FILE" && ! -L "$REPO/references/releases" ]] || die "$ARG is not a regular file (links are refused)"
[[ -x "$PY" ]] || die "$PY not found (IM's root-owned python.org signer; see the note above)"
# the signing python and its python.org base must be root-owned and not group/world-writable (SEC-IM-SIGNERBASE-2026-11-21)
for _d in "$SIGNER_VENV" "$PY_BASE"; do
  _bad="$(/usr/bin/find "$_d" \( ! -user root -o \( ! -type l \( -perm -0020 -o -perm -0002 \) \) \) -print 2>&1 | /usr/bin/head -3)"
  [[ -z "$_bad" ]] || die "$_d is not root-owned, or is group/world-writable: $_bad"
done

# ---- 2. pins: the public key and a private copy of the helper -------------------------------------------------------
[[ -f "$PUB" && ! -L "$PUB" ]] || die "pinned public key $PUB missing"
[[ "$(/usr/bin/shasum -a 256 < "$PUB" | /usr/bin/cut -d' ' -f1)" == "$PUB_SHA256" ]] || die "$PUB does not match its pinned sha256"
WORK="$(/usr/bin/mktemp -d)"; trap '/bin/rm -rf "$WORK"' EXIT
/bin/cp "$HELPER" "$WORK/sign_release.py"; /bin/chmod 400 "$WORK/sign_release.py"
[[ "$(/usr/bin/shasum -a 256 < "$WORK/sign_release.py" | /usr/bin/cut -d' ' -f1)" == "$HELPER_SHA256" ]] \
  || die "scripts/operator/sign_release.py differs from its pinned sha256 (review the change, then update HELPER_SHA256)"
H="$WORK/sign_release.py"
SUMMARY="$( cd "$WORK" && /usr/bin/env -i "$PY" -I "$H" summary "$FILE" )" || die "the record is not signable"
printf '%s\n' "$SUMMARY"
# the payload hash shown here is the one signed: the helper refuses a record whose payload differs from it
PAYLOAD_SHA256="$(printf '%s\n' "$SUMMARY" | /usr/bin/sed -n 's/^payload  *sha256 \([0-9a-f]\{64\}\)$/\1/p')"
[[ "$PAYLOAD_SHA256" =~ ^[0-9a-f]{64}$ ]] || die "the summary printed no payload sha256"
# OD15: the private key is read from the agent-denied key folder, not the Keychain. It must be a regular file (no
# symlink), owned by you, mode 600, in a non-symlink directory you own, mode 700.
KEY_DIR_="$(/usr/bin/dirname "$KEY_FILE")"
[[ -f "$KEY_FILE" && ! -L "$KEY_FILE" ]] || die "the signing key $KEY_FILE is missing or is a symlink"
[[ "$(/usr/bin/stat -f '%u' "$KEY_FILE")" == "$(/usr/bin/id -u)" ]] || die "$KEY_FILE is not owned by you"
[[ "$(/usr/bin/stat -f '%Lp' "$KEY_FILE")" == 600 ]] || die "$KEY_FILE must be mode 600"
[[ -d "$KEY_DIR_" && ! -L "$KEY_DIR_" ]] || die "$KEY_DIR_ is not a directory (or is a symlink)"
[[ "$(/usr/bin/stat -f '%u' "$KEY_DIR_")" == "$(/usr/bin/id -u)" && "$(/usr/bin/stat -f '%Lp' "$KEY_DIR_")" == 700 ]] \
  || die "$KEY_DIR_ must be a directory you own, mode 700"
/bin/bash -p "$REPO/scripts/operator/frozen-key-audit.sh" "$REPO" || die "the frozen-key audit did not pass (see above)"
echo "checks OK: record, pinned public key, helper, signing key file and the frozen-key audit"
check_only_stop "signing $ARG"

# ---- 3. sign -----------------------------------------------------------------------------------------------------
echo "Check the terms above: John and Kevin named with date and channel, recipients, publication, expiry, every file."
ask "Sign release $ID with $KEY_ID?" || die "not signed"
( cd "$WORK" && /usr/bin/env -i "$PY" -I "$H" sign "$FILE" "$PUB" "$PAYLOAD_SHA256" ) < "$KEY_FILE" \
  || die "signing failed; the record is unchanged"

# ---- 4. verify with the repository's checker, in a process without the key ----------------------------------------
"$PY" -I -c 'import sys; sys.path.insert(0, sys.argv[1]); from baseagent.analytics import releases; raise SystemExit(releases.main(["check", sys.argv[2]]))' "$REPO" "$ID" \
  || die "the signed record does not verify (expired? id mismatch?); fix it from an unsigned copy"
echo "DONE: $ARG is signed and verifies. Review it, then commit it yourself (git add $ARG)."
