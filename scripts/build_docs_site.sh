#!/usr/bin/env bash
# Build the baseAgent documentation site with the unified Obsidian Signal landing page at _site/index.html.
# Location-agnostic: resolves the repository root from this script's own path.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

python3 scripts/build_api_site.py
mkdocs build --strict

echo "Built _site/ successfully (unified landing page promoted to _site/index.html)."
