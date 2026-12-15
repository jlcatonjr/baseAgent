#!/usr/bin/env bash
# Phase 1 operator reply-send script (IM collab-watch/367 pattern).
# Displays a drafted reply from ~/.config/baseagent-watcher/outbox/, checks BOTH the STOP
# file and references/security-decisions.log.csv for an unretracted HALT, validates Condition 5
# reply safety rules, and posts via the deterministic fleet-agent[bot] executor ONLY after the
# operator types SEND verbatim.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
WATCHER_PY="$SCRIPT_DIR/baseagent_watcher.py"
CONFIG_DIR="${BASEAGENT_WATCHER_CONFIG_DIR:-$HOME/.config/baseagent-watcher}"
DECISIONS_LOG="${BASEAGENT_WATCHER_DECISIONS_LOG:-$REPO_DIR/references/security-decisions.log.csv}"
OUTBOX_DIR="$CONFIG_DIR/outbox"

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <draft-json-filename>" >&2
  ls -1 "$OUTBOX_DIR" 2>/dev/null || true
  exit 2
fi

DRAFT_FILE="$OUTBOX_DIR/$(basename "$1")"
if [[ ! -f "$DRAFT_FILE" ]]; then
  echo "Draft not found: $DRAFT_FILE" >&2
  exit 1
fi

# Condition 2: check BOTH STOP file and unretracted HALT in references/security-decisions.log.csv.
python3 "$WATCHER_PY" --check-kill-switch --config-dir "$CONFIG_DIR" --decisions-log "$DECISIONS_LOG"

# Condition 5: pre-flight reply content safety scan (no links, images, foreign @mentions, or S-5 leaks).
python3 "$WATCHER_PY" --validate-draft "$DRAFT_FILE" --config-dir "$CONFIG_DIR" --decisions-log "$DECISIONS_LOG"

python3 - "$DRAFT_FILE" <<'PY'
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
print(f"Repo:   {data['repo']}")
print(f"Target: {data['target']}")
print(f"Event:  {data['event_id']}")
print(f"SHA256: {data['body_sha256']}")
print("-" * 60)
print(data["body"])
print("-" * 60)
PY

printf "Type SEND to post this reply via the fleet-agent[bot] App executor (anything else aborts): "
read -r CONFIRM
if [[ "$CONFIRM" != "SEND" ]]; then
  echo "Aborted. Draft left in outbox."
  exit 0
fi

# Re-check kill switch, content scan, reply rate caps, mint draft_comment token from Keychain,
# assert fleet-agent[bot] identity, and post with GH_TOKEN unset and GH_CONFIG_DIR empty.
env -u GH_TOKEN -u GITHUB_TOKEN -u GH_ENTERPRISE_TOKEN -u GH_CONFIG_DIR \
  python3 "$WATCHER_PY" --send-draft "$DRAFT_FILE" --config-dir "$CONFIG_DIR" --decisions-log "$DECISIONS_LOG"
