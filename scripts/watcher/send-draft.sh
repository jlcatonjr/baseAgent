#!/usr/bin/env bash
# Phase 1 operator reply-send script (IM collab-watch/367 pattern).
# Displays a drafted reply from ~/.config/baseagent-watcher/outbox/ and sends it
# ONLY after the operator types SEND verbatim.
set -euo pipefail

CONFIG_DIR="${BASEAGENT_WATCHER_CONFIG_DIR:-$HOME/.config/baseagent-watcher}"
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

if [[ -f "$CONFIG_DIR/STOP" ]]; then
  echo "HALTED: $CONFIG_DIR/STOP is present. Remove it before sending." >&2
  exit 2
fi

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

printf "Type SEND to post this reply via the fleet-agent App executor (anything else aborts): "
read -r CONFIRM
if [[ "$CONFIRM" != "SEND" ]]; then
  echo "Aborted. Draft left in outbox."
  exit 0
fi

echo "Confirmed SEND. Handing off to deterministic fleet-agent App executor (Phase 1 operator-invoked)."
# Invoked with GH_TOKEN unset and GH_CONFIG_DIR empty by the installed IM operator wrapper.
