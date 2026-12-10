#!/usr/bin/env bash
# scripts/branch_merged_audit.sh — HK2 read-only branch hygiene audit (deletes NOTHING).
#
# Lists local branches split by whether they are already merged into main, so the operator can archive
# or delete ONLY merged ones. It never deletes, force-updates, or pushes — merged-check first, always.
# The actual delete/archive is an OPERATOR step (see tmp/by-week/2026-W35/housekeeping.plan.md HK2).
#
# Usage:  bash scripts/branch_merged_audit.sh [base]   (default base: main)
set -euo pipefail
BASE="${1:-main}"

command -v git >/dev/null 2>&1 || { echo "git not found"; exit 1; }
git rev-parse --verify "$BASE" >/dev/null 2>&1 || { echo "base branch '$BASE' not found"; exit 1; }

cur="$(git branch --show-current 2>/dev/null || echo '')"
echo "== branch hygiene audit vs '$BASE' (read-only; nothing is deleted) =="
echo

echo "-- MERGED into $BASE (safe to archive/delete, operator's call) --"
git branch --merged "$BASE" | sed 's/^[* ] //' | grep -vxE "$BASE|$cur" || echo "  (none)"

echo
echo "-- NOT merged into $BASE (KEEP — unmerged work) --"
git branch --no-merged "$BASE" | sed 's/^[* ] //' || echo "  (none)"

echo
echo "Next (OPERATOR): review the MERGED list, then for each you choose to remove:"
echo "  git branch -d <branch>        # -d refuses to delete an unmerged branch (the safety net)"
echo "Do NOT use -D (force) without re-confirming the branch is merged. No branch delete without a merged-check."
