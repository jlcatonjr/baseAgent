#!/bin/bash
# Install scripts/hooks/alignment-pre-push as this clone's pre-push hook (shared by all of the clone's worktrees).
# Refuses to replace a different existing pre-push hook. Run from any worktree of the clone.
set -euo pipefail
src="$(git rev-parse --show-toplevel)/scripts/hooks/alignment-pre-push"
dst="$(git rev-parse --git-common-dir)/hooks/pre-push"
[ -f "$src" ] || { echo "missing $src" >&2; exit 1; }
if [ -e "$dst" ] && ! cmp -s "$src" "$dst"; then
  echo "A different pre-push hook exists at $dst; merge them by hand (see Projects/AgenticCapital/integration/zi-template-conformity-2026-10-27/BRANCH_PLAN.md)." >&2; exit 1
fi
install -m 0755 "$src" "$dst"
echo "installed $dst (sha256 $(shasum -a 256 "$dst" | cut -d' ' -f1))"
